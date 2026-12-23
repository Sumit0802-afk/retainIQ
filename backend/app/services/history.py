"""What the scores looked like on earlier dates, so the dashboard can compare risk and health honestly.

Every past date uses only what was known on that date (customer_features), scored with the scorer that is live today: the
deployed model, or the points formula. Nothing is estimated. A date from before the data can support a score is left out.
"""

import io
import logging
import threading
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import Customer, ModelRun, Organization, UsageEvent
from app.services.customer_features import build_customer_features
from app.services.health import part_scores, total_score
from app.services.scoring import Signals, baseline_churn, baseline_ltv
from app.services.snapshot import Snapshot, data_version

logger = logging.getLogger("uvicorn.error")

# Weekly for the last quarter, then every 30 days for a year, which are the dates training uses too.
WEEKS = 13
MONTHS = 12
# With very many customers, only the monthly dates are worked out.
MANY_CUSTOMERS = 10_000
# Leaving risk looks back 60 days at usage.
LOOKBACK_DAYS = 60

_ROWS = text("""
SELECT f.customer_id, f.snapshot_date, f.plan, f.billing_cycle, f.seats, f.mrr, f.tenure_days, f.engagement_score, f.sessions_30d,
    f.sessions_previous_30d, f.last_active_days, f.payment_failures_90d, f.support_tickets_90d, f.revenue_to_date
FROM customer_features f JOIN customers c ON c.id = f.customer_id
WHERE c.organization_id = :org AND f.snapshot_date = ANY(:days)
ORDER BY f.snapshot_date, f.customer_id
""")


@dataclass
class History:
    """Columns with one value per customer and date."""

    days: np.ndarray
    customers: np.ndarray
    mrr: np.ndarray
    probability: np.ndarray
    ltv: np.ndarray
    sessions: np.ndarray
    engagement: np.ndarray
    health: np.ndarray

    @property
    def dates(self) -> list[int]:
        return [int(d) for d in np.unique(self.days)]

    def on(self, day: int, customer_ids: np.ndarray | None) -> "History":
        mask = self.days == day
        if customer_ids is not None:
            mask &= np.isin(self.customers, customer_ids)
        return History(*(getattr(self, name)[mask] for name in self.__dataclass_fields__))

    def __len__(self) -> int:
        return len(self.days)


EMPTY = History(*(np.array([]) for _ in range(8)))


def history_days(snapshot: Snapshot) -> list[date]:
    back = {30 * i for i in range(1, MONTHS + 1)}
    if len(snapshot.customers) <= MANY_CUSTOMERS:
        back |= {7 * i for i in range(1, WEEKS + 1)}
    return [snapshot.as_of - timedelta(days=d) for d in sorted(back, reverse=True)]


def _first_usable_day(session: Session, snapshot: Snapshot) -> date:
    first_signup = date.fromordinal(min(c.signup for c in snapshot.customers))
    if not snapshot.has_usage:
        return first_signup + timedelta(days=1)
    first_seen = session.scalar(
        select(func.min(UsageEvent.occurred_at)).join(Customer, Customer.id == UsageEvent.customer_id)
        .where(Customer.organization_id == snapshot.organization_id, UsageEvent.event_type == "session")
    )
    # Before this, everybody would look inactive only because the usage file starts later.
    return max(first_signup + timedelta(days=1), first_seen.date() + timedelta(days=LOOKBACK_DAYS))


def _deployed_model(session: Session, organization_id: int, version: str):
    run = session.scalar(select(ModelRun).where(ModelRun.organization_id == organization_id, ModelRun.version == version))
    if run is None:
        return None
    # Imported here because the model packages take a moment to load.
    import joblib

    from app.ml.deploy import ARTIFACTS

    return joblib.load(io.BytesIO(run.artifact) if run.artifact else ARTIFACTS.parents[1] / run.artifact_path)["model"]


def build_history(session: Session, snapshot: Snapshot) -> History:
    if not snapshot.customers:
        return EMPTY
    org = snapshot.organization_id
    first = _first_usable_day(session, snapshot)
    days = [d for d in history_days(snapshot) if d >= first]
    if not days:
        return EMPTY
    saved = set(session.scalars(text("""
        SELECT DISTINCT f.snapshot_date FROM customer_features f JOIN customers c ON c.id = f.customer_id
        WHERE c.organization_id = :org AND f.snapshot_date = ANY(:days)
    """), {"org": org, "days": days}))
    missing = [d for d in days if d not in saved]
    if missing:
        # An import must not change the data halfway.
        session.execute(select(Organization.id).where(Organization.id == org).with_for_update(key_share=True))
        for day in missing:
            build_customer_features(session, org, day)
        session.commit()
    rows = session.execute(_ROWS, {"org": org, "days": days}).mappings().all()
    if not rows:
        return EMPTY

    column = lambda name, kind=float: np.array([r[name] for r in rows], dtype=kind)
    last_active = np.array([r["last_active_days"] if r["last_active_days"] is not None else r["tenure_days"] for r in rows], float)
    mrr, revenue = column("mrr"), column("revenue_to_date")
    sessions, previous, engagement = column("sessions_30d"), column("sessions_previous_30d"), column("engagement_score")
    failures, tickets = column("payment_failures_90d"), column("support_tickets_90d")

    churn_model, ltv_model = _deployed_model(session, org, snapshot.churn_source), _deployed_model(session, org, snapshot.ltv_source)
    features = None
    if churn_model is not None or ltv_model is not None:
        from app.ml.dataset import feature_row

        features = np.array([feature_row(r) for r in rows], dtype=np.float64)
    if churn_model is not None:
        probability = np.round(churn_model.predict_proba(features)[:, 1].astype(float), 4)
    else:
        probability = np.array([
            baseline_churn(Signals(int(e), int(s), int(p), int(a), int(f), int(t), snapshot.has_usage))[0]
            for e, s, p, a, f, t in zip(engagement, sessions, previous, last_active, failures, tickets)
        ])
    if ltv_model is not None:
        expected = np.clip(ltv_model.predict(features).astype(float), 0, None)
    else:
        expected = np.array([baseline_ltv(m, p) for m, p in zip(mrr, probability)])
    health = total_score(part_scores(engagement, sessions, previous, last_active, failures, tickets), snapshot.has_usage)
    return History(
        days=np.array([r["snapshot_date"].toordinal() for r in rows]), customers=column("customer_id", np.int64), mrr=mrr,
        probability=probability, ltv=revenue + expected, sessions=sessions, engagement=engagement, health=health,
    )


_cache: dict[int, tuple[tuple, History]] = {}
_locks: dict[int, threading.Lock] = {}
_guard = threading.Lock()


def get_history(session: Session, snapshot: Snapshot) -> History:
    """Past scores only change when the data or a model does, so they are kept until then."""
    org = snapshot.organization_id
    key = (data_version(org), snapshot.as_of, snapshot.churn_source, snapshot.ltv_source, len(snapshot.customers))
    with _guard:
        lock = _locks.setdefault(org, threading.Lock())
    # Two requests at once would otherwise both do the work.
    with lock:
        cached = _cache.get(org)
        if cached and cached[0] == key:
            return cached[1]
        try:
            history = build_history(session, snapshot)
        except (OSError, EOFError, ImportError, AttributeError, KeyError, ValueError):
            # A model that can't be opened. Mixing two scorers in one line would show a change that never happened.
            logger.exception("Can't score earlier dates for company %s", org)
            history = EMPTY
        _cache[org] = (key, history)
        return history


def clear_history() -> None:
    _cache.clear()

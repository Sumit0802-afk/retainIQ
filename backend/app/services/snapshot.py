"""Loads every customer of a workspace with their current signals and scores.

The analytics endpoints all work from this one list, so their figures always agree. It is kept in memory for
CACHE_SECONDS, because building it reads every customer's history.
"""

import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy import exists, func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ChurnPrediction, Customer, CustomerFeature, LtvPrediction, ModelRun, UsageEvent
from app.services.customer_features import FULL_ENGAGEMENT_SESSIONS
from app.services.scoring import BASELINE_NAME, Signals, band_for, baseline_churn, baseline_ltv


@dataclass
class CustomerRecord:
    """One customer as the API sends it, plus day numbers for date arithmetic."""

    db_id: int
    id: str
    name: str
    company: str
    email: str
    city: str
    plan: str
    billing_cycle: str
    seats: int
    mrr: float
    signup_date: str
    cancelled_date: str | None
    status: str
    engagement: int
    last_active_days: int
    payment_failures90d: int
    support_tickets90d: int
    churn_probability: float
    risk_band: str
    risk_drivers: list[dict]
    revenue_to_date: float
    predicted_ltv: float
    ltv: float
    weekly_usage: list[int]
    industry: str
    # Health and history are worked out from these, on the same days as the scores.
    sessions30d: int
    sessions_previous30d: int
    ever_active: bool
    signup: int = field(repr=False)
    cancelled: float = field(repr=False)


@dataclass
class Snapshot:
    organization_id: int
    as_of: date
    customers: list[CustomerRecord]
    # Where the scores came from, for example "Rule-based baseline" or "churn-0.1.0".
    churn_source: str
    ltv_source: str
    # False when the company has never added usage data, so silence says nothing about a customer.
    has_usage: bool = True

    @property
    def today(self) -> int:
        return self.as_of.toordinal()

    @property
    def current(self) -> list[CustomerRecord]:
        return [c for c in self.customers if c.cancelled_date is None]

    def find(self, code: str) -> CustomerRecord | None:
        return next((c for c in self.customers if c.id == code), None)


# Signals are measured just before `ref`: the snapshot date, or the day a customer cancelled.
_CUSTOMERS = text("""
SELECT c.id, c.code, c.name, COALESCE(c.company, '') AS company, c.email, COALESCE(c.city, '') AS city,
    COALESCE(c.industry, '') AS industry, c.status,
    c.signup_date, c.cancelled_date, s.plan, s.billing_cycle, s.seats, s.mrr,
    COALESCE(u.recent, 0) AS recent, COALESCE(u.previous, 0) AS previous, COALESCE(u.tickets, 0) AS tickets,
    (r.day - (l.last_seen AT TIME ZONE 'UTC')::date) AS last_active_days, (r.day - c.signup_date) AS tenure_days,
    w.weekly, COALESCE(p.failures, 0) AS failures, COALESCE(p.revenue, 0) AS revenue
FROM customers c
CROSS JOIN LATERAL (
    SELECT LEAST(COALESCE(c.cancelled_date, CAST(:as_of AS date)), CAST(:as_of AS date)) AS day,
        CAST(LEAST(COALESCE(c.cancelled_date, CAST(:as_of AS date)), CAST(:as_of AS date)) AS timestamp) AT TIME ZONE 'UTC' AS at
) r
JOIN LATERAL (
    SELECT plan, billing_cycle, seats, mrr FROM subscriptions s WHERE s.customer_id = c.id ORDER BY s.start_date DESC LIMIT 1
) s ON true
LEFT JOIN LATERAL (
    SELECT
        SUM(e.quantity) FILTER (WHERE e.event_type = 'session' AND e.occurred_at >= r.at - INTERVAL '30 days')::int AS recent,
        SUM(e.quantity) FILTER (WHERE e.event_type = 'session' AND e.occurred_at < r.at - INTERVAL '30 days'
            AND e.occurred_at >= r.at - INTERVAL '60 days')::int AS previous,
        SUM(e.quantity) FILTER (WHERE e.event_type = 'support_ticket')::int AS tickets
    FROM usage_events e
    WHERE e.customer_id = c.id AND e.occurred_at < r.at AND e.occurred_at >= r.at - INTERVAL '90 days'
) u ON true
LEFT JOIN LATERAL (
    SELECT e.occurred_at AS last_seen FROM usage_events e
    WHERE e.customer_id = c.id AND e.event_type = 'session' AND e.occurred_at < r.at
    ORDER BY e.occurred_at DESC LIMIT 1
) l ON true
CROSS JOIN LATERAL (
    SELECT array_agg(COALESCE(t.total, 0) ORDER BY g.week) AS weekly
    FROM generate_series(0, 11) g(week)
    LEFT JOIN (
        SELECT 11 - FLOOR(EXTRACT(EPOCH FROM r.at - e.occurred_at) / 604800)::int AS week, SUM(e.quantity)::int AS total
        FROM usage_events e
        WHERE e.customer_id = c.id AND e.event_type = 'session' AND e.occurred_at < r.at AND e.occurred_at >= r.at - INTERVAL '84 days'
        GROUP BY 1
    ) t ON t.week = g.week
) w
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) FILTER (WHERE y.status = 'failed' AND y.attempted_at >= r.at - INTERVAL '90 days')::int AS failures,
        SUM(y.amount) FILTER (WHERE y.status = 'succeeded') AS revenue
    FROM invoices i JOIN payments y ON y.invoice_id = i.id
    WHERE i.customer_id = c.id AND y.attempted_at < r.at
) p ON true
WHERE c.organization_id = :org AND c.signup_date <= :as_of
ORDER BY c.code
""")


def as_of_date(session: Session, organization_id: int) -> date:
    """The newest feature snapshot, so figures match the data the scores were built from."""
    newest = session.scalar(
        select(func.max(CustomerFeature.snapshot_date))
        .join(Customer, Customer.id == CustomerFeature.customer_id)
        .where(Customer.organization_id == organization_id)
    )
    return newest or datetime.now(timezone.utc).date()


def _deployed(session: Session, organization_id: int, model_type: str) -> ModelRun | None:
    return session.scalar(
        select(ModelRun).where(ModelRun.organization_id == organization_id, ModelRun.model_type == model_type, ModelRun.status == "deployed")
    )


def _latest_predictions(session: Session, model, run: ModelRun | None, as_of: date) -> dict[int, object]:
    if run is None:
        return {}
    day = session.scalar(select(func.max(model.snapshot_date)).where(model.model_run_id == run.id, model.snapshot_date <= as_of))
    if day is None:
        return {}
    rows = session.scalars(select(model).where(model.model_run_id == run.id, model.snapshot_date == day))
    return {row.customer_id: row for row in rows}


def _has_usage(session: Session, organization_id: int) -> bool:
    return bool(session.scalar(select(exists().where(
        UsageEvent.customer_id == Customer.id, Customer.organization_id == organization_id, UsageEvent.event_type == "session"))))


def build_snapshot(session: Session, organization_id: int) -> Snapshot:
    as_of = as_of_date(session, organization_id)
    has_usage = _has_usage(session, organization_id)
    churn_run = _deployed(session, organization_id, "churn")
    ltv_run = _deployed(session, organization_id, "ltv")
    churn_predictions = _latest_predictions(session, ChurnPrediction, churn_run, as_of)
    ltv_predictions = _latest_predictions(session, LtvPrediction, ltv_run, as_of)

    records = []
    for row in session.execute(_CUSTOMERS, {"org": organization_id, "as_of": as_of}).mappings():
        mrr = float(row["mrr"])
        cancelled = row["cancelled_date"]
        signals = Signals(
            engagement=min(100, round(100 * row["recent"] / FULL_ENGAGEMENT_SESSIONS)),
            sessions_30d=row["recent"],
            sessions_previous_30d=row["previous"],
            last_active_days=row["last_active_days"] if row["last_active_days"] is not None else row["tenure_days"],
            payment_failures_90d=row["failures"],
            support_tickets_90d=row["tickets"],
            has_usage=has_usage,
        )
        probability, drivers = baseline_churn(signals)
        prediction = churn_predictions.get(row["id"])
        if prediction is not None and cancelled is None:
            probability = float(prediction.probability)
            drivers = [{"detail": "", **d} for d in prediction.drivers]
        predicted = 0.0
        if cancelled is None:
            ltv_row = ltv_predictions.get(row["id"])
            predicted = float(ltv_row.predicted_revenue_12m) if ltv_row is not None else baseline_ltv(mrr, probability)
        revenue = round(float(row["revenue"]))
        records.append(CustomerRecord(
            db_id=row["id"], id=row["code"], name=row["name"], company=row["company"], email=row["email"], city=row["city"],
            plan=row["plan"], billing_cycle=row["billing_cycle"], seats=row["seats"], mrr=mrr,
            signup_date=row["signup_date"].isoformat(), cancelled_date=cancelled.isoformat() if cancelled else None,
            status=row["status"], engagement=signals.engagement, last_active_days=signals.last_active_days,
            payment_failures90d=signals.payment_failures_90d, support_tickets90d=signals.support_tickets_90d,
            churn_probability=probability, risk_band=band_for(probability), risk_drivers=drivers,
            revenue_to_date=revenue, predicted_ltv=predicted, ltv=revenue + predicted, weekly_usage=list(row["weekly"]),
            industry=row["industry"], sessions30d=row["recent"], sessions_previous30d=row["previous"], ever_active=row["last_active_days"] is not None,
            signup=row["signup_date"].toordinal(), cancelled=cancelled.toordinal() if cancelled else float("inf"),
        ))

    return Snapshot(
        organization_id=organization_id, as_of=as_of, customers=records,
        churn_source=churn_run.version if churn_predictions else BASELINE_NAME,
        ltv_source=ltv_run.version if ltv_predictions else BASELINE_NAME,
        has_usage=has_usage,
    )


_cache: dict[int, tuple[float, Snapshot]] = {}
_refreshing: set[int] = set()
# Goes up whenever a company's data changes, so a snapshot that was already being built from the old data isn't kept.
_versions: Counter[int] = Counter()
_lock = threading.Lock()


def _build_and_keep(session: Session, organization_id: int) -> Snapshot:
    with _lock:
        version = _versions[organization_id]
    snapshot = build_snapshot(session, organization_id)
    with _lock:
        if version == _versions[organization_id]:
            _cache[organization_id] = (time.monotonic() + settings.cache_seconds, snapshot)
    return snapshot


def _refresh(organization_id: int) -> None:
    from app.db.session import SessionLocal
    from app.db.tenancy import company

    try:
        with SessionLocal() as session, company(session, organization_id):
            _build_and_keep(session, organization_id)
    finally:
        with _lock:
            _refreshing.discard(organization_id)


def refresh_in_background(organization_id: int) -> None:
    with _lock:
        if organization_id in _refreshing:
            return
        _refreshing.add(organization_id)
    threading.Thread(target=_refresh, args=(organization_id,), daemon=True).start()


def get_snapshot(session: Session, organization_id: int) -> Snapshot:
    """Returns the cached snapshot. Once it is older than CACHE_SECONDS, a new one is built in the
    background while the old one is still served, so no request waits for the rebuild."""
    with _lock:
        cached = _cache.get(organization_id)
    if cached is None:
        return _build_and_keep(session, organization_id)
    if cached[0] <= time.monotonic():
        refresh_in_background(organization_id)
    return cached[1]


def forget_snapshot(organization_id: int) -> None:
    """Call after a company's data or scores change, so its next request reads the database again."""
    with _lock:
        _versions[organization_id] += 1
        _cache.pop(organization_id, None)


def data_version(organization_id: int) -> int:
    """Changes whenever a company's data or scores change."""
    with _lock:
        return _versions[organization_id]


def clear_snapshots() -> None:
    """Forgets every snapshot, so the next request reads the database again."""
    with _lock:
        _cache.clear()

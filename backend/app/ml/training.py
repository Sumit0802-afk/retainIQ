"""Trains both models on one company's data. Each one goes live only if it beats its baseline.

A model is skipped, with the reason, when the company has too little history to learn from and to grade it on.
"""

from datetime import date, datetime, timedelta, timezone

import numpy as np
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.ml import leaving, ltv
from app.ml.dataset import LEAVING_WINDOW_DAYS, LTV_WINDOW_DAYS, Dataset, build_dataset, snapshot_dates
from app.ml.deploy import current_customers, deploy, record_run, write_predictions
from app.models import Customer, Invoice, Payment, UsageEvent
from app.services.snapshot import as_of_date

# Two monthly snapshots each for validation and testing, and at least two to learn from.
MIN_SNAPSHOTS = 6
MIN_LEAVERS = 30
MIN_LEAVERS_GRADED = 3
MIN_PAYING = 30


def _known(data: Dataset, as_of: date, window: int) -> list[date]:
    """Snapshot dates whose answer is already known."""
    return sorted({d for d in data.snapshots if d + timedelta(days=window) <= as_of})


def why_no_churn_model(data: Dataset, as_of: date) -> str | None:
    days = _known(data, as_of, LEAVING_WINDOW_DAYS)
    if len(days) < MIN_SNAPSHOTS:
        return f"It needs about {MIN_SNAPSHOTS + 2} months of customer history, and your data covers less."
    leavers = lambda some: int(data.left_soon[np.isin(data.snapshots, some)].sum())
    if leavers(days[:-4]) < MIN_LEAVERS or min(leavers(days[-4:-2]), leavers(days[-2:])) < MIN_LEAVERS_GRADED:
        return "Too few customers have left so far for a model to find a pattern."
    return None


def why_no_ltv_model(data: Dataset, as_of: date | None) -> str | None:
    if as_of is None:
        return "It learns from payments, and no payments file has been added."
    days = _known(data, as_of, LTV_WINDOW_DAYS)
    if len(days) < MIN_SNAPSHOTS:
        return f"It needs about {MIN_SNAPSHOTS + 12} months of payments, and your data covers less."
    graded = data.where(np.isin(data.snapshots, days[-2:]))
    if (graded.X[:, ltv.MRR] > 0).sum() < MIN_PAYING or not graded.revenue_next_12m.any():
        return "Too few paying customers have a full year of payments."
    return None


def _event_day(value: datetime | None) -> date | None:
    return value.astimezone(timezone.utc).date() if value else None


def train_all(session: Session, organization_id: int, dry_run: bool = False, months: int = 24) -> dict:
    started = datetime.now(timezone.utc)
    as_of = as_of_date(session, organization_id)
    mine = Customer.organization_id == organization_id
    first_use = _event_day(session.scalar(select(func.min(UsageEvent.occurred_at)).join(Customer, Customer.id == UsageEvent.customer_id).where(mine, UsageEvent.event_type == "session")))
    first_paid, last_paid = map(_event_day, session.execute(
        select(func.min(Payment.attempted_at), func.max(Payment.attempted_at)).join(Invoice, Invoice.id == Payment.invoice_id)
        .join(Customer, Customer.id == Invoice.customer_id).where(mine)
    ).one())
    synthetic = bool(session.scalar(select(exists().where(mine, Customer.is_synthetic))))

    days = snapshot_dates(as_of, months=months)
    if first_use:
        # Before the usage data begins, everyone would look inactive. The features look back 60 days.
        days = [d for d in days if d >= first_use + timedelta(days=60)] or [as_of]
    data = build_dataset(session, organization_id, days)
    today = current_customers(data, as_of)

    # A year of revenue is only complete if the payments cover the whole year.
    paid_until = min(as_of, last_paid + timedelta(days=31)) if last_paid else None
    with_payments = data.where(data.snapshots >= first_paid) if first_paid else data
    plans = [
        ("churn", leaving, data, as_of, why_no_churn_model, "XGBoost classifier", "Logistic regression", "pr_auc", "calibration"),
        ("ltv", ltv, with_payments, paid_until, why_no_ltv_model, "XGBoost regressor", "Monthly revenue x 12", "r2", "groups"),
    ]
    outcome = {}
    for model_type, module, rows, until, why_not, algorithm, baseline_name, primary, evaluation in plans:
        reason = why_not(rows, until)
        if reason:
            outcome[model_type] = {"skipped": reason, "deployed": False, "predictions": 0}
            continue
        result = module.train(rows, until)
        ours, theirs = result["xgboost"][primary], result["baseline"][primary]
        outcome[model_type] = {"score": ours, "baseline": theirs, "metric": primary, "deployed": False, "predictions": 0}
        if dry_run:
            continue
        run = record_run(
            session, organization_id, model_type, algorithm=algorithm, baseline_algorithm=baseline_name,
            metrics={k: v for k, v in result["xgboost"].items() if k != "threshold"},
            baseline={k: v for k, v in result["baseline"].items() if k != "threshold"},
            evaluation=result[evaluation], importance=result["importance"], split=result["split"].description, rows=len(result["split"].train),
            started=started, model=result["model"], synthetic=synthetic,
        )
        outcome[model_type]["version"] = run.version
        if ours > theirs:
            deploy(session, run)
            outcome[model_type]["deployed"] = True
            outcome[model_type]["predictions"] = write_predictions(session, run, result["model"], today, as_of)
    return outcome

"""Records a training run, and deploys it only when it beats its baseline on the main score.

A deployed run writes one prediction per current customer. The API then shows those instead of the formula.
"""

import io
import logging
from datetime import date, datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import xgboost as xgb
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.ml.dataset import FEATURES, Dataset, build_dataset
from app.models import ChurnPrediction, LtvPrediction, ModelRun

# Where models were kept before they moved into the database.
ARTIFACTS = Path(__file__).resolve().parents[3] / "ml" / "artifacts"

# Plain-language reasons shown on the customer page. Several features can share one reason.
REASONS = {
    "engagement_score": "Low engagement", "usage_change": "Falling usage", "sessions_30d": "Falling usage",
    "sessions_previous_30d": "Falling usage", "last_active_days": "Inactivity", "payment_failures_90d": "Failed payments",
    "support_tickets_90d": "Support tickets", "tenure_days": "Account age", "plan_free": "Plan", "plan_premium": "Plan",
    "plan_business": "Plan", "annual_billing": "Billing", "seats": "Account size", "mrr": "Account size", "revenue_to_date": "Account size",
}


def _detail(reason: str, x: dict) -> str:
    return {
        "Low engagement": f"Engagement score {x['engagement_score']:.0f} of 100",
        "Falling usage": f"{x['sessions_30d']:.0f} sessions in 30 days, {x['sessions_previous_30d']:.0f} the month before",
        "Inactivity": f"Last active {x['last_active_days']:.0f} days ago",
        "Failed payments": f"{x['payment_failures_90d']:.0f} in the last 90 days",
        "Support tickets": f"{x['support_tickets_90d']:.0f} in the last 90 days",
        "Account age": f"Customer for {x['tenure_days']:.0f} days",
    }.get(reason, "")


def drivers(model, X: np.ndarray, probabilities: np.ndarray) -> list[list[dict]]:
    """Why each customer got their score: the features that pushed it up, scaled to add up to the probability."""
    contributions = model.get_booster().predict(xgb.DMatrix(X, feature_names=FEATURES), pred_contribs=True)[:, :-1]
    result = []
    for row, contrib, probability in zip(X, contributions, probabilities):
        values = dict(zip(FEATURES, row))
        pushed: dict[str, float] = {}
        for name, amount in zip(FEATURES, contrib):
            if amount > 0:
                pushed[REASONS[name]] = pushed.get(REASONS[name], 0) + float(amount)
        total = sum(pushed.values())
        ranked = sorted(pushed.items(), key=lambda pair: -pair[1])[:4]
        result.append([
            {"label": reason, "detail": _detail(reason, values), "points": round(float(probability * amount / total), 4)}
            for reason, amount in ranked if total and probability * amount / total >= 0.005
        ])
    return result


def record_run(
    session: Session, organization_id: int, model_type: str, *, algorithm: str, baseline_algorithm: str, metrics: dict, baseline: dict,
    evaluation: list, importance: list, split: str, rows: int, started: datetime, model, synthetic: bool,
) -> ModelRun:
    version = f"{'leaving' if model_type == 'churn' else 'ltv'}-{started:%Y%m%d-%H%M%S}"
    artifact = io.BytesIO()
    joblib.dump({"model": model, "features": FEATURES}, artifact, compress=3)
    run = ModelRun(
        organization_id=organization_id, model_type=model_type, version=version, algorithm=algorithm, baseline_algorithm=baseline_algorithm,
        status="completed", metrics={**metrics, "evaluation": evaluation, "importance": importance}, baseline_metrics=baseline,
        parameters={"features": len(FEATURES), **{k: v for k, v in model.get_params().items() if v is not None and isinstance(v, (int, float, str)) and v == v}}, data_split={"description": split}, training_rows=rows,
        trained_on_synthetic=synthetic, artifact=artifact.getvalue(), started_at=started, finished_at=datetime.now(timezone.utc),
    )
    session.add(run)
    session.flush()
    return run


def deploy(session: Session, run: ModelRun) -> None:
    """Makes `run` the only deployed model of its type. The earlier one is archived, not deleted."""
    session.execute(
        update(ModelRun).where(ModelRun.organization_id == run.organization_id, ModelRun.model_type == run.model_type, ModelRun.status == "deployed")
        .values(status="archived")
    )
    session.flush()
    run.status = "deployed"
    session.flush()


def write_predictions(session: Session, run: ModelRun, model, current: Dataset, day: date) -> int:
    """One prediction per customer who is subscribed on `day`."""
    table = ChurnPrediction if run.model_type == "churn" else LtvPrediction
    session.execute(delete(table).where(table.model_run_id == run.id, table.snapshot_date == day))
    if run.model_type == "churn":
        probabilities = model.predict_proba(current.X)[:, 1]
        reasons = drivers(model, current.X, probabilities)
        rows = [
            ChurnPrediction(customer_id=int(c), model_run_id=run.id, snapshot_date=day, probability=round(float(p), 4), drivers=d)
            for c, p, d in zip(current.customer_ids, probabilities, reasons)
        ]
    else:
        revenue = np.clip(model.predict(current.X), 0, None)
        rows = [
            LtvPrediction(customer_id=int(c), model_run_id=run.id, snapshot_date=day, predicted_revenue_12m=round(float(v), 2))
            for c, v in zip(current.customer_ids, revenue)
        ]
    session.add_all(rows)
    session.flush()
    return len(rows)


def rescore(session: Session, organization_id: int, day: date) -> None:
    """Scores everyone again with the deployed models, after new data arrives."""
    runs = session.scalars(select(ModelRun).where(ModelRun.organization_id == organization_id, ModelRun.status == "deployed")).all()
    current = build_dataset(session, organization_id, [day]) if runs else None
    for run in runs:
        table = ChurnPrediction if run.model_type == "churn" else LtvPrediction
        session.execute(delete(table).where(table.model_run_id == run.id))
        try:
            model = joblib.load(io.BytesIO(run.artifact) if run.artifact else ARTIFACTS.parents[1] / run.artifact_path)["model"]
        except Exception:
            # The model is gone or unreadable, for example an old file on a new computer. The formula takes over until the next training.
            logging.getLogger("uvicorn.error").exception("Can't open the model %s", run.version)
            run.status = "archived"
            continue
        if len(current):
            write_predictions(session, run, model, current, day)
    session.flush()


def current_customers(data: Dataset, day: date) -> Dataset:
    return data.where(data.snapshots == day)


def deployed_version(session: Session, organization_id: int, model_type: str) -> str | None:
    return session.scalar(select(ModelRun.version).where(
        ModelRun.organization_id == organization_id, ModelRun.model_type == model_type, ModelRun.status == "deployed"))

"""Model Monitor data, read from model_runs.

The training code (step 5A) should save its results in this shape:
    metrics            {"pr_auc": 0.61, "recall": 0.72, ..., "evaluation": [{"label", "predicted", "actual"}], "importance": [{"label", "value"}]}
    baseline_metrics   the same metric names, for the simple baseline
    parameters         {"features": 24, ...}
    data_split         {"description": "Time-based: train to Aug, validate Sep, test Oct"}
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ModelRun
from app.services.campaigns import value

METRICS = {
    "churn": [
        ("pr_auc", "PR-AUC", "How well the model ranks customers who cancel above those who stay.", "decimal", True),
        ("recall", "Recall", "Share of cancelling customers the model caught.", "decimal", True),
        ("precision", "Precision", "Share of flagged customers who did cancel.", "decimal", True),
        ("f1", "F1", "Balance of precision and recall.", "decimal", True),
    ],
    "ltv": [
        ("r2", "R²", "Share of the variation in revenue the model explains.", "decimal", True),
        ("mae", "MAE", "Average size of the error per customer.", "currency", False),
        ("rmse", "RMSE", "Like MAE, but large misses count for more.", "currency", False),
    ],
}
DETAILS = {
    "churn": ("Leaving risk model", "Cancels within 30 days of the snapshot date", "PR-AUC", "pr_auc", "Calibration"),
    "ltv": ("LTV model", "Revenue over the 12 months after the snapshot date", "R²", "r2", "Predicted against actual"),
}


def _run_out(run: ModelRun, primary: str) -> dict:
    minutes = (run.finished_at - run.started_at).total_seconds() / 60 if run.finished_at else 0
    status = value(run.status) if value(run.status) in ("deployed", "failed") else "archived"
    return {
        "version": run.version, "date": run.started_at.date().isoformat(), "algorithm": run.algorithm, "rows": run.training_rows or 0,
        "duration_minutes": round(minutes, 1), "score": float(run.metrics.get(primary, 0) or 0), "status": status,
    }


def list_models(session: Session, organization_id: int) -> list[dict]:
    """One entry for each model type that has a deployed run. Empty until a model is trained."""
    result = []
    for model_type, (name, target, primary_label, primary, evaluation_title) in DETAILS.items():
        runs = list(session.scalars(
            select(ModelRun).where(ModelRun.organization_id == organization_id, ModelRun.model_type == model_type,
                                   ModelRun.status != "running").order_by(ModelRun.started_at.desc())
        ))
        deployed = next((r for r in runs if value(r.status) == "deployed"), None)
        if deployed is None:
            continue
        metrics = [
            {"id": key, "label": label, "help": help_, "value": float(deployed.metrics[key]),
             "baseline": float(deployed.baseline_metrics.get(key, 0)), "format": fmt, "higher_is_better": higher}
            for key, label, help_, fmt, higher in METRICS[model_type] if key in deployed.metrics
        ]
        worse = [m["label"] for m in metrics if (m["value"] < m["baseline"]) == m["higher_is_better"] and m["value"] != m["baseline"]]
        result.append({
            "id": model_type, "name": name, "target": target, "algorithm": deployed.algorithm,
            "baseline_algorithm": deployed.baseline_algorithm or "None", "version": deployed.version,
            "split": deployed.data_split.get("description", ""), "features": int(deployed.parameters.get("features", 0)),
            "trained_on": (deployed.finished_at or deployed.started_at).date().isoformat(),
            "status": "watch" if worse or deployed.trained_on_synthetic else "healthy",
            "status_reason": (
                f"Worse than the baseline on {', '.join(worse)}." if worse
                else "Trained on synthetic data, so its scores say nothing about real customers." if deployed.trained_on_synthetic
                else "Better than the baseline on every metric."
            ),
            "primary_metric": primary_label, "metrics": metrics,
            "runs": [_run_out(r, primary) for r in runs],
            "evaluation_title": evaluation_title,
            "evaluation": deployed.metrics.get("evaluation", []),
            "importance": deployed.metrics.get("importance", []),
        })
    return result

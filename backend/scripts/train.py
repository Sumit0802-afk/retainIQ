"""Lesson 5: trains both models, and puts each one live only if it beats its baseline.

    python -m scripts.train
    python -m scripts.train --dry-run     grade the models, save nothing

Restart the API afterwards, so the website reads the new scores.
"""

import argparse
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.ml import leaving, ltv
from app.ml.dataset import build_dataset, snapshot_dates
from app.ml.deploy import current_customers, deploy, record_run, write_predictions
from app.models import Organization
from app.services.snapshot import as_of_date


def train_all(session: Session, organization_id: int, dry_run: bool = False, months: int = 24) -> dict:
    started = datetime.now(timezone.utc)
    as_of = as_of_date(session, organization_id)
    data = build_dataset(session, organization_id, snapshot_dates(as_of, months=months))
    today = current_customers(data, as_of)
    outcome = {}

    churn = leaving.train(data, as_of)
    ltv_result = ltv.train(data, as_of)
    plans = [
        ("churn", churn, "XGBoost classifier", "Logistic regression", "pr_auc", True, churn["calibration"]),
        ("ltv", ltv_result, "XGBoost regressor", "Monthly revenue x 12", "r2", True, ltv_result["groups"]),
    ]
    for model_type, result, algorithm, baseline_name, primary, higher_is_better, evaluation in plans:
        ours, theirs = result["xgboost"][primary], result["baseline"][primary]
        wins = ours > theirs if higher_is_better else ours < theirs
        outcome[model_type] = {"score": ours, "baseline": theirs, "metric": primary, "deployed": False, "predictions": 0}
        if dry_run:
            continue
        metrics = {k: v for k, v in result["xgboost"].items() if k != "threshold"}
        baseline = {k: v for k, v in result["baseline"].items() if k != "threshold"}
        run = record_run(
            session, organization_id, model_type, algorithm=algorithm, baseline_algorithm=baseline_name, metrics=metrics, baseline=baseline,
            evaluation=evaluation, importance=result["importance"], split=result["split"].description, rows=len(result["split"].train),
            started=started, model=result["model"],
        )
        outcome[model_type]["version"] = run.version
        if wins:
            deploy(session, run)
            outcome[model_type]["deployed"] = True
            outcome[model_type]["predictions"] = write_predictions(session, run, result["model"], today, as_of)
    return outcome


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="grade the models but save nothing")
    args = parser.parse_args()
    with Session(engine) as session, session.begin():
        org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        outcome = train_all(session, org.id, dry_run=args.dry_run)
        if args.dry_run:
            session.rollback()

    names = {"churn": "Leaving Risk", "ltv": "LTV"}
    for model_type, o in outcome.items():
        verdict = "beats" if o["score"] > o["baseline"] else "does NOT beat"
        print(f"{names[model_type]}: {o['metric']} {o['score']:.3f} {verdict} the baseline's {o['baseline']:.3f}")
        if o["deployed"]:
            print(f"  Deployed {o['version']}, {o['predictions']:,} customers scored.")
        elif not args.dry_run:
            print(f"  Saved {o['version']} but kept it off the website.")
    if not args.dry_run:
        print("\nRestart the API (Ctrl+C, then uvicorn again) to see the new scores on the website.")


if __name__ == "__main__":
    main()

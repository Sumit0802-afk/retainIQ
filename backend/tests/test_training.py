"""Training on a small synthetic workspace: a model is recorded, and deployed only if it beats its baseline."""

from datetime import date

from sqlalchemy import func, select

from app.ml.training import train_all
from app.models import ChurnPrediction, Customer, LtvPrediction, ModelRun, Organization
from scripts.seed import seed


def test_training_records_and_deploys(db):
    seed(db, 600, 3, date(2026, 12, 15), reset=False)
    org = db.scalar(select(Organization))
    outcome = train_all(db, org.id)

    runs = db.scalars(select(ModelRun)).all()
    assert {r.model_type.value if hasattr(r.model_type, "value") else r.model_type for r in runs} == {"churn", "ltv"}
    current = db.scalar(select(func.count()).select_from(Customer).where(Customer.cancelled_date.is_(None)))
    for model_type, table in (("churn", ChurnPrediction), ("ltv", LtvPrediction)):
        o = outcome[model_type]
        count = db.scalar(select(func.count()).select_from(table))
        if o["deployed"]:
            assert o["score"] > o["baseline"] and count == o["predictions"] == current
        else:
            assert count == 0
    churn = db.scalar(select(ChurnPrediction).order_by(ChurnPrediction.probability.desc()))
    if churn is not None:
        assert sum(d["points"] for d in churn.drivers) <= float(churn.probability) + 0.01


def test_dry_run_saves_nothing(db):
    seed(db, 300, 4, date(2026, 12, 15), reset=False)
    org = db.scalar(select(Organization))
    train_all(db, org.id, dry_run=True)
    assert db.scalar(select(func.count()).select_from(ModelRun)) == 0

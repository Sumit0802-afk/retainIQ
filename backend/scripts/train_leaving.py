"""Lesson 3: trains the Leaving Risk model and grades it against the baseline. Saves nothing to the website yet.

    python -m scripts.train_leaving
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.ml.dataset import build_dataset, snapshot_dates
from app.ml.leaving import train
from app.models import Organization
from app.services.snapshot import as_of_date


def main() -> None:
    with Session(engine) as session, session.begin():
        org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        as_of = as_of_date(session, org.id)
        data = build_dataset(session, org.id, snapshot_dates(as_of, months=24))

    result = train(data, as_of)
    split = result["split"]
    print(split.description)
    for name, part in (("Train", split.train), ("Validation", split.validation), ("Test", split.test)):
        print(f"  {name:<11} {len(part):>6,} rows, {int(part.left_soon.sum()):>4} left ({part.left_soon.mean() * 100:.1f}%)")

    print("\nScores on the test months (higher is better):")
    print(f"  {'':<22}{'PR-AUC':>8}{'Recall':>8}{'Precision':>11}{'F1':>7}")
    for name in ("baseline", "xgboost"):
        r = result[name]
        label = "Logistic regression" if name == "baseline" else "XGBoost"
        print(f"  {label:<22}{r['pr_auc']:>8.3f}{r['recall']:>8.3f}{r['precision']:>11.3f}{r['f1']:>7.3f}")
    print(f"  {'Guessing at random':<22}{split.test.left_soon.mean():>8.3f}")

    print("\nWhat the model looks at most:")
    for item in result["importance"]:
        print(f"  {item['label']:<28} {'#' * round(item['value'] * 60)} {item['value']:.2f}")

    print("\nIs the risk honest? Predicted vs actual, test months:")
    for point in result["calibration"][-4:]:
        print(f"  predicted {point['predicted'] * 100:5.1f}%   actually left {point['actual'] * 100:5.1f}%")


if __name__ == "__main__":
    main()

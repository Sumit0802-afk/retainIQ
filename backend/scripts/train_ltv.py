"""Lesson 4: trains the LTV model and grades it against the baseline. Saves nothing to the website yet.

    python -m scripts.train_ltv
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.ml.dataset import build_dataset, snapshot_dates
from app.ml.ltv import train
from app.models import Organization
from app.services.formatting import format_currency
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
        print(f"  {name:<11} {len(part):>6,} rows, average next-12-month revenue {format_currency(part.revenue_next_12m.mean())}")

    print("\nScores on the test months:")
    print(f"  {'':<26}{'R2':>7}{'MAE':>11}{'RMSE':>11}")
    for name, label in (("baseline", "MRR x 12 (baseline)"), ("xgboost", "XGBoost")):
        r = result[name]
        print(f"  {label:<26}{r['r2']:>7.3f}{format_currency(r['mae']):>11}{format_currency(r['rmse']):>11}")
    print("  R2: closer to 1 is better.  MAE and RMSE: average error per customer, lower is better.")

    print("\nWhat the model looks at most:")
    for item in result["importance"]:
        print(f"  {item['label']:<28} {'#' * round(item['value'] * 60)} {item['value']:.2f}")

    print("\nPaying customers in 5 groups, predicted vs actual average:")
    for g in result["groups"]:
        print(f"  {g['label']:<8} predicted {format_currency(g['predicted']):>8}   actual {format_currency(g['actual']):>8}")


if __name__ == "__main__":
    main()

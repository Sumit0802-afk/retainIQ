"""Lesson 2: builds the training rows and prints a summary. Changes nothing except customer_features.

    python -m scripts.build_dataset
"""

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.ml.dataset import FEATURES, build_dataset, snapshot_dates
from app.models import Organization
from app.services.snapshot import as_of_date


def main() -> None:
    with Session(engine) as session, session.begin():
        org = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        as_of = as_of_date(session, org.id)
        days = snapshot_dates(as_of, months=24)
        data = build_dataset(session, org.id, days)

    print(f"Snapshots: {len(days)} dates, from {days[0]} to {days[-1]}")
    print(f"Rows: {len(data):,} (one per customer per snapshot)")
    print(f"Features per row: {len(FEATURES)}")
    print()
    print("Snapshot     Customers  Left in next 30 days")
    counts, left = Counter(data.snapshots), Counter(data.snapshots[data.left_soon])
    for day in days[-6:]:
        print(f"{day}   {counts[day]:>8,}  {left[day]:>6,}")
    print()
    first = data.X[0]
    print("Example row (first customer, first snapshot):")
    for name, value in zip(FEATURES, first):
        print(f"  {name:<22} {value:,.2f}")
    print(f"  -> left in next 30 days: {bool(data.left_soon[0])}")


if __name__ == "__main__":
    main()

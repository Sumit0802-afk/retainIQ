"""Training rows for the Leaving Risk and LTV models.

Each row is one customer on one past snapshot date. Features come from customer_features, which only reads data
from before that date. Labels come from what happened afterwards, so the model never sees the future it predicts.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.customer_features import build_customer_features

# Order matters: models are trained and read with these columns.
FEATURES = [
    "plan_premium", "plan_business", "plan_free", "annual_billing", "seats", "mrr", "tenure_days", "engagement_score",
    "sessions_30d", "sessions_previous_30d", "usage_change", "last_active_days", "payment_failures_90d",
    "support_tickets_90d", "revenue_to_date",
]

LEAVING_WINDOW_DAYS = 30
LTV_WINDOW_DAYS = 365

_ROWS = text("""
SELECT f.customer_id, f.snapshot_date, f.plan, f.billing_cycle, f.seats, f.mrr, f.tenure_days, f.engagement_score,
    f.sessions_30d, f.sessions_previous_30d, f.last_active_days, f.payment_failures_90d, f.support_tickets_90d,
    f.revenue_to_date,
    (c.cancelled_date IS NOT NULL AND c.cancelled_date >= f.snapshot_date
        AND c.cancelled_date < f.snapshot_date + :leaving) AS left_soon,
    COALESCE((
        SELECT SUM(y.amount) FROM invoices i JOIN payments y ON y.invoice_id = i.id
        WHERE i.customer_id = f.customer_id AND y.status = 'succeeded'
          AND y.attempted_at >= CAST(f.snapshot_date AS timestamp) AT TIME ZONE 'UTC'
          AND y.attempted_at < CAST(f.snapshot_date + :ltv AS timestamp) AT TIME ZONE 'UTC'
    ), 0) AS revenue_next_12m
FROM customer_features f JOIN customers c ON c.id = f.customer_id
WHERE c.organization_id = :org AND f.snapshot_date = ANY(:days)
ORDER BY f.snapshot_date, f.customer_id
""")


@dataclass
class Dataset:
    customer_ids: np.ndarray
    snapshots: np.ndarray  # date objects
    X: np.ndarray
    left_soon: np.ndarray
    revenue_next_12m: np.ndarray

    def where(self, mask: np.ndarray) -> "Dataset":
        return Dataset(self.customer_ids[mask], self.snapshots[mask], self.X[mask], self.left_soon[mask], self.revenue_next_12m[mask])

    def __len__(self) -> int:
        return len(self.customer_ids)


def feature_row(r) -> list[float]:
    plan = r["plan"].value if hasattr(r["plan"], "value") else r["plan"]
    cycle = r["billing_cycle"].value if hasattr(r["billing_cycle"], "value") else r["billing_cycle"]
    previous = r["sessions_previous_30d"]
    last_active = r["last_active_days"] if r["last_active_days"] is not None else r["tenure_days"]
    return [
        plan == "Premium", plan == "Business", plan == "Free", cycle == "Annual", r["seats"], float(r["mrr"]),
        r["tenure_days"], r["engagement_score"], r["sessions_30d"], previous,
        (r["sessions_30d"] - previous) / previous if previous else 0.0,
        last_active, r["payment_failures_90d"], r["support_tickets_90d"], float(r["revenue_to_date"]),
    ]


def snapshot_dates(as_of: date, months: int, step_days: int = 30) -> list[date]:
    """Past snapshot dates, oldest first, ending at `as_of`."""
    return [as_of - timedelta(days=step_days * i) for i in range(months, -1, -1)]


def build_dataset(session: Session, organization_id: int, days: list[date]) -> Dataset:
    for day in days:
        build_customer_features(session, organization_id, day)
    rows = session.execute(_ROWS, {"org": organization_id, "days": days, "leaving": LEAVING_WINDOW_DAYS, "ltv": LTV_WINDOW_DAYS}).mappings().all()
    return Dataset(
        customer_ids=np.array([r["customer_id"] for r in rows], dtype=np.int64),
        snapshots=np.array([r["snapshot_date"] for r in rows], dtype=object),
        X=np.array([feature_row(r) for r in rows], dtype=np.float64).reshape(len(rows), len(FEATURES)),
        left_soon=np.array([bool(r["left_soon"]) for r in rows]),
        revenue_next_12m=np.array([float(r["revenue_next_12m"]) for r in rows]),
    )

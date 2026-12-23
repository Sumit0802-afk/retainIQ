"""Customer search, filtering and sorting. Matches frontend/src/services/customers.ts."""

from app.services.analytics import Metrics
from app.services.snapshot import CustomerRecord

SORT_KEYS = {"name", "plan", "status", "mrr", "engagement", "churnProbability", "ltv", "signupDate"}
_ATTRIBUTES = {"churnProbability": "churn_probability", "signupDate": "signup_date"}


def _sort_value(c: CustomerRecord, key: str):
    if key == "churnProbability":
        # Cancelled customers have no current risk, so they sort below everyone else.
        return -1 if c.cancelled_date else c.churn_probability
    return getattr(c, _ATTRIBUTES.get(key, key))


def search_customers(
    metrics: Metrics, *, search: str | None, plan: str | None, status: str | None, risk: str | None, segment: str | None,
    page: int, page_size: int, sort: str, direction: str,
) -> dict:
    term = (search or "").strip().lower()
    source = metrics.segment_members(segment) if segment and segment != "all" else metrics.all
    rows = [
        c for c in source
        if (not term or term in f"{c.name} {c.company} {c.email} {c.id}".lower())
        and (not plan or plan == "all" or c.plan == plan)
        and (not status or status == "all" or (not c.cancelled_date if status == "current" else c.status == status))
        and (not risk or risk == "all" or (not c.cancelled_date and c.risk_band == risk))
    ]
    # Sort by id first, so equal values keep a stable order in both directions.
    rows.sort(key=lambda c: c.id)
    rows.sort(key=lambda c: _sort_value(c, sort), reverse=direction == "desc")
    # A page past the end shows the last page.
    page = min(page, max(1, -(-len(rows) // page_size)))
    start = (page - 1) * page_size
    return {"rows": rows[start:start + page_size], "total": len(rows), "page": page, "page_size": page_size}

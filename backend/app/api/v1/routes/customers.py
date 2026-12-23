from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_metrics
from app.schemas.common import CustomerStatus, Plan, RiskBand, SegmentId
from app.schemas.customer import CustomerOut, Paginated
from app.services.analytics import Metrics
from app.services.customers import search_customers

router = APIRouter(tags=["customers"])

SortKey = Literal["name", "plan", "status", "mrr", "engagement", "churnProbability", "ltv", "signupDate"]


@router.get("/customers", response_model=Paginated[CustomerOut])
def list_customers(
    search: str | None = Query(None, max_length=100),
    plan: Plan | Literal["all"] | None = None,
    status: CustomerStatus | Literal["current", "all"] | None = None,
    risk: RiskBand | Literal["all"] | None = None,
    segment: SegmentId | Literal["all"] | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=200),
    sort: SortKey = "churnProbability",
    direction: Literal["asc", "desc"] = "desc",
    metrics: Metrics = Depends(get_metrics),
):
    return search_customers(metrics, search=search, plan=plan, status=status, risk=risk, segment=segment,
                            page=page, page_size=page_size, sort=sort, direction=direction)


@router.get("/customers/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: str, metrics: Metrics = Depends(get_metrics)):
    customer = metrics.snapshot.find(customer_id)
    if customer is None:
        raise HTTPException(404, "Customer not found.")
    return customer

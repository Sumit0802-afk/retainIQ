from typing import Generic, TypeVar

from pydantic import Field

from app.schemas.common import BillingCycle, CamelModel, CustomerStatus, Plan, RiskBand

T = TypeVar("T")


class RiskDriver(CamelModel):
    label: str
    detail: str
    points: float


class CustomerOut(CamelModel):
    id: str
    name: str
    company: str
    email: str
    city: str
    plan: Plan
    billing_cycle: BillingCycle
    seats: int
    mrr: float
    signup_date: str
    cancelled_date: str | None
    status: CustomerStatus
    engagement: int
    last_active_days: int
    payment_failures90d: int = Field(alias="paymentFailures90d")
    support_tickets90d: int = Field(alias="supportTickets90d")
    churn_probability: float
    risk_band: RiskBand
    risk_drivers: list[RiskDriver]
    revenue_to_date: float
    predicted_ltv: float
    ltv: float
    weekly_usage: list[int]


class Paginated(CamelModel, Generic[T]):
    rows: list[T]
    total: int
    page: int
    page_size: int

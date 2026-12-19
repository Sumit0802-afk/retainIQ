from typing import Literal

from app.schemas.common import CamelModel, MetricFormat, Plan, RiskBand, SegmentId
from app.schemas.customer import CustomerOut


class TimelinePoint(CamelModel):
    label: str
    period: str
    customers: int
    mrr: float
    new_customers: int
    churned: int
    churn_rate: float


class Kpi(CamelModel):
    id: str
    label: str
    value: float
    format: MetricFormat
    change: float
    change_unit: Literal["%", "pts"]
    higher_is_better: bool
    trend: list[float]


class PlanShare(CamelModel):
    plan: Plan
    customers: int
    mrr: float
    share: float


class SimulationPool(CamelModel):
    customers: int
    mrr: float
    monthly_churn: float


class SimulationMonth(CamelModel):
    label: str
    baseline: float
    scenario: float
    cumulative_net: float


class SimulationResult(CamelModel):
    pool: SimulationPool
    reached: int
    retained: int
    gross_saved: float
    discount_cost: float
    contact_cost: float
    net_saved: float
    return_on_spend: float | None
    break_even_month: int | None
    months: list[SimulationMonth]


class RevenueImpact(CamelModel):
    at_risk_customers: int
    at_risk_mrr: float
    result: SimulationResult


class DashboardData(CamelModel):
    kpis: list[Kpi]
    growth: list[TimelinePoint]
    plans: list[PlanShare]
    at_risk: list[CustomerOut]
    revenue_impact: RevenueImpact


class Bucket(CamelModel):
    label: str
    count: int
    period: str | None = None
    band: RiskBand | None = None


class RiskBandSummary(CamelModel):
    band: RiskBand
    customers: int
    mrr: float
    average_probability: float


class DriverSummary(CamelModel):
    label: str
    customers: int
    average_points: float


class PlanChurn(CamelModel):
    plan: Plan
    churn_rate: float
    churned: int


class ChurnData(CamelModel):
    churn_rate: float
    previous_churn_rate: float
    churned: int
    mrr_lost: float
    at_risk_customers: int
    at_risk_mrr: float
    trend: list[TimelinePoint]
    distribution: list[Bucket]
    bands: list[RiskBandSummary]
    drivers: list[DriverSummary]
    by_plan: list[PlanChurn]
    high_risk: list[CustomerOut]


class PlanLtv(CamelModel):
    plan: Plan
    customers: int
    to_date: float
    predicted: float
    mrr: float


class LtvTier(CamelModel):
    label: str
    description: str
    customers: int
    ltv: float
    share: float


class LtvData(CamelModel):
    average_ltv: float
    average_predicted: float
    average_to_date: float
    total_predicted: float
    distribution: list[Bucket]
    by_plan: list[PlanLtv]
    tiers: list[LtvTier]
    top: list[CustomerOut]


class Segment(CamelModel):
    id: SegmentId
    name: str
    group: Literal["Plan", "Value and risk", "Engagement"]
    rule: str
    customers: int
    share: float
    mrr: float
    average_ltv: float
    average_engagement: float
    average_risk: float
    # Keys are plan names, so they are written out rather than camelCased.
    plan_mix: dict[str, float]
    top: list[CustomerOut]


class SimulationPools(CamelModel):
    medium: SimulationPool
    high: SimulationPool
    critical: SimulationPool

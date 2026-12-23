from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import CamelModel, MetricFormat, RiskBand, SegmentId
from app.schemas.customer import CustomerOut

Interval = Literal["auto", "day", "week", "month", "year"]
Preset = Literal["7d", "30d", "90d", "12m", "all", "custom"]
HealthBand = Literal["healthy", "attention", "unhealthy"]
Priority = Literal["high", "medium", "low"]
ViewName = Literal["admin", "manager", "analyst"]


class TrendPoint(CamelModel):
    date: str
    label: str
    value: float


class PlanValue(CamelModel):
    label: str
    value: float | None


class DashboardKpi(CamelModel):
    id: str
    label: str
    # Empty when the data can't answer it. `missing` then says why.
    value: float | None
    format: MetricFormat
    note: str
    previous: float | None
    change: float | None
    change_unit: Literal["%", "pts"]
    compared_to: str | None
    higher_is_better: bool
    trend: list[TrendPoint]
    by_plan: list[PlanValue]
    # The comparison and trend of this card come from /dashboard/history.
    needs_history: bool
    missing: str | None


class DashboardMeta(CamelModel):
    as_of: str
    start: str
    end: str
    first_day: str
    days: int
    interval: Literal["day", "week", "month", "year"]
    customers: int
    all_customers: int
    churn_source: str
    ltv_source: str
    has_usage: bool
    has_health: bool
    industries: list[str]


class DashboardPoint(CamelModel):
    label: str
    period: str
    # The first or last month or year of the range may not be a whole one.
    partial: bool
    start: str
    end: str
    customers: int
    new_customers: int
    lost_customers: int
    mrr: float
    new_mrr: float
    lost_mrr: float
    net_mrr: float
    churn_rate: float | None
    retention: float | None
    revenue_retention: float | None
    collected: float
    recovered: float
    paid: int
    failed: int


class BandRow(CamelModel):
    band: RiskBand
    customers: int
    mrr: float
    revenue_at_risk: float


class SegmentRow(CamelModel):
    id: SegmentId
    name: str
    group: Literal["Plan", "Value and risk", "Engagement"]
    rule: str
    customers: int
    share: float
    mrr: float
    average_ltv: float
    average_risk: float
    average_engagement: float
    revenue_at_risk: float


class LtvBucket(CamelModel):
    label: str
    count: int
    min: float
    max: float | None


class CohortRow(CamelModel):
    label: str
    start: str
    end: str
    customers: int
    rates: list[float]


class RevenueRow(CamelModel):
    id: str
    label: str
    value: float
    previous: float | None
    change: float | None
    higher_is_better: bool


class PastRevenue(CamelModel):
    label: str
    actual: float


class ForecastMonth(CamelModel):
    label: str
    expected: float
    nobody_leaves: float
    with_campaign: float


class Forecast(CamelModel):
    past: list[PastRevenue]
    months: list[ForecastMonth]
    campaign_customers: int


class RevenueData(CamelModel):
    has_payments: bool
    at_risk: float
    predicted: float
    mrr: float
    arr: float
    lifetime: float
    comparison: list[RevenueRow]
    forecast: Forecast


class HealthBandRow(CamelModel):
    band: HealthBand
    customers: int
    mrr: float


class HealthPart(CamelModel):
    key: str
    label: str
    weight: float
    help: str
    score: float | None


class PaymentHealth(CamelModel):
    success_rate: float | None
    failed: int
    past_due: int
    past_due_mrr: float


class UsageWeek(CamelModel):
    label: str
    sessions: float


class HealthData(CamelModel):
    average: float | None
    bands: list[HealthBandRow]
    parts: list[HealthPart]
    ignored_parts: list[str]
    payments: PaymentHealth
    usage: list[UsageWeek]
    usage_customers: int


class DashboardOverview(CamelModel):
    meta: DashboardMeta
    kpis: list[DashboardKpi]
    timeline: list[DashboardPoint]
    risk_bands: list[BandRow]
    segments: list[SegmentRow]
    ltv_distribution: list[LtvBucket]
    cohorts: list[CohortRow]
    revenue: RevenueData
    health: HealthData


class HistoryPoint(CamelModel):
    date: str
    label: str
    customers: int
    active: int
    high: int
    medium: int
    low: int
    probability: float
    revenue_at_risk: float
    ltv: float
    engagement: float
    sessions: float
    health: float
    healthy_share: float


class HistoryKpi(CamelModel):
    id: str
    previous: float | None
    change: float | None
    compared_to: str | None
    trend: list[TrendPoint]


class DashboardHistory(CamelModel):
    points: list[HistoryPoint]
    kpis: list[HistoryKpi]
    enough: bool


class DashboardCustomer(CustomerOut):
    industry: str
    revenue_at_risk: float
    main_reason: str | None
    main_reason_detail: str
    # Empty when they never had a session.
    last_active_date: str | None
    next_step: str
    health: int | None
    health_band: HealthBand | None


class Target(CamelModel):
    """The customers, or the page, behind an insight or action."""

    view: str | None = None
    member_of: str | None = None
    sort: str | None = None
    href: str | None = None


class Evidence(CamelModel):
    label: str
    value: str


class Insight(CamelModel):
    topic: str
    title: str
    insight: str
    impact: str
    action: str
    priority: Priority
    evidence: list[Evidence]
    target: Target
    written_by: Literal["gemini", "rules"] = "rules"


class RelatedCustomer(CamelModel):
    id: str
    name: str


class RecommendedAction(CamelModel):
    id: str
    title: str
    reason: str
    impact: str
    priority: Priority
    customers: int
    top: list[RelatedCustomer]
    target: Target
    campaign_segment: SegmentId | None
    written_by: Literal["gemini", "rules"] = "rules"


class InsightReport(CamelModel):
    insights: list[Insight]
    actions: list[RecommendedAction]
    source: Literal["gemini", "rules"]
    generated_at: datetime | None
    outdated: bool
    ai_available: bool
    note: str | None


class Widget(CamelModel):
    id: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9-]+$")
    visible: bool


class LayoutUpdate(CamelModel):
    view: ViewName
    # Left out when only switching to another view.
    widgets: list[Widget] | None = Field(None, max_length=60)


class LayoutOut(CamelModel):
    # Empty until this person chooses a view. The website then goes by their role.
    active_view: ViewName | None
    layouts: dict[ViewName, list[Widget]]



from typing import Literal

from pydantic import Field

from app.schemas.common import CamelModel, MetricFormat


class ChatTable(CamelModel):
    columns: list[str]
    rows: list[list[str]]


class ChatLink(CamelModel):
    label: str
    href: str


class ChatTurn(CamelModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=4000)


class AssistantQuestion(CamelModel):
    question: str = Field(min_length=1, max_length=1000)
    # Earlier messages of the same chat, oldest first, so follow-up questions make sense.
    history: list[ChatTurn] = Field(default=[], max_length=10)


class AssistantReply(CamelModel):
    text: str
    table: ChatTable | None = None
    links: list[ChatLink] | None = None
    # Set when the reply did not come from Gemini, and says why.
    note: str | None = None


class ReportColumn(CamelModel):
    key: str
    label: str
    numeric: bool


class ReportSummary(CamelModel):
    label: str
    value: str


class ChartPoint(CamelModel):
    label: str
    value: float


class Report(CamelModel):
    id: Literal["analytics", "churn", "ltv", "revenue"]
    name: str
    description: str
    period: str
    summary: list[ReportSummary]
    chart: list[ChartPoint]
    chart_title: str
    chart_format: MetricFormat
    columns: list[ReportColumn]
    # Keys are column keys from the report, so they are sent as they are.
    rows: list[dict[str, str | float]]


class ExportNote(CamelModel):
    format: Literal["csv", "json"]
    rows: int = Field(ge=0, le=1_000_000)


class AppNotification(CamelModel):
    id: str
    title: str
    detail: str
    href: str
    when: str


class ModelRunOut(CamelModel):
    version: str
    date: str
    algorithm: str
    rows: int
    duration_minutes: float
    score: float
    status: Literal["deployed", "archived", "failed"]


class ModelMetric(CamelModel):
    id: str
    label: str
    help: str
    value: float
    baseline: float
    format: Literal["decimal", "currency"]
    higher_is_better: bool


class EvaluationPoint(CamelModel):
    label: str
    predicted: float
    actual: float


class ImportancePoint(CamelModel):
    label: str
    value: float


class ModelInfo(CamelModel):
    id: Literal["churn", "ltv"]
    name: str
    target: str
    algorithm: str
    baseline_algorithm: str
    version: str
    split: str
    features: int
    trained_on: str
    status: Literal["healthy", "watch"]
    status_reason: str
    primary_metric: str
    metrics: list[ModelMetric]
    runs: list[ModelRunOut]
    evaluation_title: str
    evaluation: list[EvaluationPoint]
    importance: list[ImportancePoint]

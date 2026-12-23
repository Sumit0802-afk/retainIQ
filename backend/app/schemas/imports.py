from datetime import date
from typing import Literal

from app.schemas.common import CamelModel, Plan

ImportKind = Literal["customers", "usage", "payments", "tickets"]


class ImportField(CamelModel):
    key: str
    label: str
    help: str
    required: bool


class ImportProblem(CamelModel):
    # The row's number in a spreadsheet, where the column names are row 1.
    row: int
    column: str
    value: str
    message: str


class PlanMatch(CamelModel):
    # The company's own name for the plan, and the one of ours it counts as.
    name: str
    customers: int
    plan: Plan


class DateExample(CamelModel):
    text: str
    date: date


class ImportPreview(CamelModel):
    columns: list[str]
    # Keys are the file's own column names, so they are sent as they are.
    samples: dict[str, list[str]]
    fields: list[ImportField]
    mapping: dict[str, str | None]
    # Labels of required fields without a column. Rows aren't checked until this is empty.
    missing: list[str]
    rows: int
    good_rows: int
    bad_rows: int
    new_customers: int
    updated_customers: int
    # At most 1,000. `bad_rows` is always the full count.
    problems: list[ImportProblem]
    plans: list[PlanMatch]
    date_order: Literal["day", "month"]
    # False when no date in the file shows whether the day or the month comes first.
    date_order_sure: bool
    # A date whose meaning depends on the order. Empty when there is none.
    date_example: DateExample | None


class ImportResult(CamelModel):
    saved: int
    skipped: int
    created: int
    updated: int


class ImportedFile(CamelModel):
    kind: ImportKind
    rows: int
    customers: int
    first: date | None
    last: date | None


class LiveModel(CamelModel):
    version: str
    trained_on: date


class TrainingResult(CamelModel):
    id: Literal["churn", "ltv"]
    name: str
    status: Literal["deployed", "not_better", "skipped"]
    message: str


class TrainingState(CamelModel):
    status: Literal["idle", "running", "done", "failed"]
    results: list[TrainingResult]
    # What went wrong, when status is failed.
    error: str | None


class ImportOverview(CamelModel):
    is_demo: bool
    # Figures are worked out for this day. Empty while there are no customers.
    as_of: date | None
    files: list[ImportedFile]
    warnings: list[str]
    # Empty while the simple formula is in use.
    churn_model: LiveModel | None
    ltv_model: LiveModel | None
    training: TrainingState

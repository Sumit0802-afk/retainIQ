from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, Computed, DateTime, ForeignKey, Index, LargeBinary, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, choice
from app.models.enums import ModelRunStatus, ModelType

# The same limits as bandFor() in the frontend.
RISK_BAND_SQL = (
    "CASE WHEN probability >= 0.6 THEN 'critical' WHEN probability >= 0.35 THEN 'high' "
    "WHEN probability >= 0.15 THEN 'medium' ELSE 'low' END"
)


class ModelRun(IdMixin, Base):
    __tablename__ = "model_runs"
    __table_args__ = (
        UniqueConstraint("organization_id", "model_type", "version"),
        CheckConstraint("finished_at >= started_at", name="finishes_after_start"),
        Index(
            "uq_model_runs_one_deployed", "organization_id", "model_type",
            unique=True, postgresql_where=text("status = 'deployed'"),
        ),
    )

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    model_type: Mapped[ModelType] = mapped_column(choice(ModelType, "model_type"))
    version: Mapped[str] = mapped_column(String(40))
    algorithm: Mapped[str] = mapped_column(String(80))
    baseline_algorithm: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[ModelRunStatus] = mapped_column(
        choice(ModelRunStatus, "status"), server_default=ModelRunStatus.RUNNING.value
    )
    # For example {"pr_auc": 0.61, "recall": 0.72}.
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    baseline_metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    # Dates of the train, validation and test periods.
    data_split: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    training_rows: Mapped[int | None]
    trained_on_synthetic: Mapped[bool]
    # The trained model itself. Hosting services erase files on every restart, so a copy lives here.
    # Read only when it is asked for, because lists of runs don't need it.
    artifact: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    # Models trained before that column existed are only in this file.
    artifact_path: Mapped[str | None] = mapped_column(String(255))
    error: Mapped[str | None]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ChurnPrediction(IdMixin, Base):
    __tablename__ = "churn_predictions"
    __table_args__ = (
        UniqueConstraint("customer_id", "model_run_id", "snapshot_date"),
        CheckConstraint("probability BETWEEN 0 AND 1", name="probability_range"),
        Index("ix_churn_predictions_model_run_id_snapshot_date", "model_run_id", "snapshot_date", "probability"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    model_run_id: Mapped[int] = mapped_column(ForeignKey("model_runs.id", ondelete="CASCADE"))
    snapshot_date: Mapped[date]
    # Likelihood of cancelling within 30 days of the snapshot.
    probability: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    # Worked out by the database, so it always agrees with the probability.
    risk_band: Mapped[str] = mapped_column(String(10), Computed(RISK_BAND_SQL, persisted=True))
    # For example [{"label": "Low engagement", "points": 0.31}].
    drivers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LtvPrediction(IdMixin, Base):
    __tablename__ = "ltv_predictions"
    __table_args__ = (
        UniqueConstraint("customer_id", "model_run_id", "snapshot_date"),
        CheckConstraint("predicted_revenue_12m >= 0", name="revenue_not_negative"),
        Index("ix_ltv_predictions_model_run_id_snapshot_date", "model_run_id", "snapshot_date"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    model_run_id: Mapped[int] = mapped_column(ForeignKey("model_runs.id", ondelete="CASCADE"))
    snapshot_date: Mapped[date]
    # Expected revenue in INR over the 12 months after the snapshot.
    predicted_revenue_12m: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

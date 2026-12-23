from datetime import date, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class DashboardLayout(IdMixin, TimestampMixin, Base):
    """How one person arranged their dashboard in one workspace."""

    __tablename__ = "dashboard_layouts"
    __table_args__ = (UniqueConstraint("user_id", "organization_id"),)

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # "admin", "manager" or "analyst": the arrangement that is open now.
    active_view: Mapped[str] = mapped_column(String(20))
    # For example {"manager": [{"id": "kpis", "visible": true}]}. A view that isn't here uses its default.
    layouts: Mapped[dict[str, Any]] = mapped_column(JSONB)


class DashboardInsight(IdMixin, Base):
    """The latest insights Gemini wrote for one set of filters."""

    __tablename__ = "dashboard_insights"
    __table_args__ = (UniqueConstraint("organization_id", "scope"),)

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # The filters as text, such as "range=90d&plan=Premium".
    scope: Mapped[str] = mapped_column(String(400))
    as_of: Mapped[date]
    # Insights and reasons, each with the figures they were written from.
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin, choice
from app.models.enums import AssignmentGroup, CampaignChannel, CampaignStatus, OfferType, SegmentId


class Campaign(IdMixin, TimestampMixin, Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint("end_date > start_date", name="ends_after_start"),
        CheckConstraint("holdout_percent BETWEEN 0 AND 30", name="holdout_range"),
        CheckConstraint(
            "(offer = 'Discount' AND discount_percent BETWEEN 5 AND 50) OR (offer <> 'Discount' AND discount_percent = 0)",
            name="discount_matches_offer",
        ),
        Index("ix_campaigns_organization_id_status", "organization_id", "status"),
    )

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    segment: Mapped[SegmentId] = mapped_column(choice(SegmentId, "segment"))
    channel: Mapped[CampaignChannel] = mapped_column(choice(CampaignChannel, "channel"))
    offer: Mapped[OfferType] = mapped_column(choice(OfferType, "offer"))
    discount_percent: Mapped[int] = mapped_column(server_default=text("0"))
    holdout_percent: Mapped[int] = mapped_column(server_default=text("10"))
    message: Mapped[str] = mapped_column(String(600))
    status: Mapped[CampaignStatus] = mapped_column(
        choice(CampaignStatus, "status"), server_default=CampaignStatus.DRAFT.value
    )
    start_date: Mapped[date]
    end_date: Mapped[date]


class CampaignAssignment(IdMixin, Base):
    """Which customers a campaign covers, and who is held back for comparison."""

    __tablename__ = "campaign_assignments"
    __table_args__ = (
        UniqueConstraint("campaign_id", "customer_id"),
        CheckConstraint("assignment_group <> 'holdout' OR contacted_at IS NULL", name="holdout_not_contacted"),
    )

    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"))
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    assignment_group: Mapped[AssignmentGroup] = mapped_column(choice(AssignmentGroup, "assignment_group"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CampaignOutcome(IdMixin, TimestampMixin, Base):
    """What happened afterwards. Holdout customers have outcomes too."""

    __tablename__ = "campaign_outcomes"
    __table_args__ = (CheckConstraint("cost >= 0", name="cost_not_negative"),)

    assignment_id: Mapped[int] = mapped_column(ForeignKey("campaign_assignments.id", ondelete="CASCADE"), unique=True)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Empty until the campaign's result is measured.
    retained: Mapped[bool | None]
    revenue_after: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default=text("0"))
    measured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

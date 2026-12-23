from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdMixin, TimestampMixin, choice
from app.models.enums import BillingCycle, CustomerStatus, InvoiceStatus, PaymentStatus, Plan, UsageEventType


class Customer(IdMixin, TimestampMixin, Base):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("organization_id", "code"),
        CheckConstraint("(status = 'cancelled') = (cancelled_date IS NOT NULL)", name="cancelled_has_date"),
        CheckConstraint("cancelled_date >= signup_date", name="cancelled_after_signup"),
        Index("ix_customers_organization_id_status", "organization_id", "status"),
        Index("ix_customers_organization_id_signup_date", "organization_id", "signup_date"),
        Index("ix_customers_organization_id_cancelled_date", "organization_id", "cancelled_date"),
    )

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    # The ID people see, such as CUST0000001. Imported customers keep the ID from their company's own system.
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(120))
    company: Mapped[str | None] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(80))
    industry: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[CustomerStatus] = mapped_column(
        choice(CustomerStatus, "status"), server_default=CustomerStatus.ACTIVE.value
    )
    signup_date: Mapped[date]
    cancelled_date: Mapped[date | None]
    # Keeps generated records separate from real ones, as docs/ml-methodology.md requires.
    is_synthetic: Mapped[bool] = mapped_column(server_default=text("false"))

    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="customer", passive_deletes=True)


class Subscription(IdMixin, TimestampMixin, Base):
    """One row per plan period. A plan change closes one row and opens another."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("seats >= 1", name="seats_positive"),
        CheckConstraint("mrr >= 0", name="mrr_not_negative"),
        CheckConstraint("plan <> 'Free' OR mrr = 0", name="free_has_no_mrr"),
        CheckConstraint("end_date >= start_date", name="ends_after_start"),
        Index("uq_subscriptions_one_open", "customer_id", unique=True, postgresql_where=text("end_date IS NULL")),
        Index("ix_subscriptions_customer_id_start_date", "customer_id", "start_date"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    plan: Mapped[Plan] = mapped_column(choice(Plan, "plan"))
    billing_cycle: Mapped[BillingCycle] = mapped_column(choice(BillingCycle, "billing_cycle"))
    seats: Mapped[int] = mapped_column(server_default=text("1"))
    # Monthly recurring revenue in INR. Yearly plans are divided by 12.
    mrr: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    start_date: Mapped[date]
    end_date: Mapped[date | None]

    customer: Mapped[Customer] = relationship(back_populates="subscriptions")


class Invoice(IdMixin, TimestampMixin, Base):
    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_not_negative"),
        CheckConstraint("period_end > period_start", name="period_order"),
        CheckConstraint("(status = 'paid') = (paid_at IS NOT NULL)", name="paid_has_date"),
        UniqueConstraint("subscription_id", "period_start"),
        Index("ix_invoices_customer_id_issued_date", "customer_id", "issued_date"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    subscription_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), server_default="INR")
    status: Mapped[InvoiceStatus] = mapped_column(choice(InvoiceStatus, "status"))
    period_start: Mapped[date]
    period_end: Mapped[date]
    issued_date: Mapped[date]
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Payment(IdMixin, Base):
    """One row per attempt, so failed payments stay on record."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_payments_invoice_id_attempted_at", "invoice_id", "attempted_at"),
        Index("ix_payments_failed_at", "attempted_at", postgresql_where=text("status = 'failed'")),
    )

    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    status: Mapped[PaymentStatus] = mapped_column(choice(PaymentStatus, "status"))
    method: Mapped[str | None] = mapped_column(String(40))
    failure_reason: Mapped[str | None] = mapped_column(String(120))
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class UsageEvent(IdMixin, Base):
    """Product activity and support tickets. `quantity` lets one row stand for many sessions."""

    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index("ix_usage_events_customer_id_event_type_occurred_at", "customer_id", "event_type", "occurred_at"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    event_type: Mapped[UsageEventType] = mapped_column(choice(UsageEventType, "event_type"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    quantity: Mapped[int] = mapped_column(server_default=text("1"))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))


class CustomerFeature(IdMixin, Base):
    """What was known about a customer at the start of `snapshot_date`, and nothing later."""

    __tablename__ = "customer_features"
    __table_args__ = (
        UniqueConstraint("customer_id", "snapshot_date"),
        CheckConstraint("engagement_score BETWEEN 0 AND 100", name="engagement_range"),
        Index("ix_customer_features_snapshot_date", "snapshot_date"),
    )

    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))
    snapshot_date: Mapped[date]
    plan: Mapped[Plan] = mapped_column(choice(Plan, "plan"))
    billing_cycle: Mapped[BillingCycle] = mapped_column(choice(BillingCycle, "billing_cycle"))
    seats: Mapped[int]
    mrr: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    tenure_days: Mapped[int]
    engagement_score: Mapped[int]
    sessions_30d: Mapped[int]
    sessions_previous_30d: Mapped[int]
    # Empty when the customer has never had a session.
    last_active_days: Mapped[int | None]
    payment_failures_90d: Mapped[int]
    support_tickets_90d: Mapped[int]
    revenue_to_date: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

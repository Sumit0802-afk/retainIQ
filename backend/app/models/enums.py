"""Allowed values. These match the names used in frontend/src/types/index.ts."""

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class CodePurpose(str, Enum):
    VERIFY_EMAIL = "verify_email"
    VERIFY_PHONE = "verify_phone"
    LOGIN = "login"
    RESET_PASSWORD = "reset_password"


class CustomerStatus(str, Enum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"


class Plan(str, Enum):
    FREE = "Free"
    PREMIUM = "Premium"
    BUSINESS = "Business"


class BillingCycle(str, Enum):
    MONTHLY = "Monthly"
    ANNUAL = "Annual"


class InvoiceStatus(str, Enum):
    OPEN = "open"
    PAID = "paid"
    VOID = "void"


class PaymentStatus(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class UsageEventType(str, Enum):
    SESSION = "session"
    FEATURE_USED = "feature_used"
    SUPPORT_TICKET = "support_ticket"


class ModelType(str, Enum):
    CHURN = "churn"
    LTV = "ltv"


class ModelRunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    DEPLOYED = "deployed"
    ARCHIVED = "archived"
    FAILED = "failed"


class SegmentId(str, Enum):
    PREMIUM = "premium"
    BUSINESS = "business"
    FREE = "free"
    HIGH_VALUE = "high-value"
    AT_RISK = "at-risk"
    POWER_USERS = "power-users"
    STEADY = "steady"
    DRIFTING = "drifting"
    DORMANT = "dormant"


class CampaignChannel(str, Enum):
    EMAIL = "Email"
    IN_APP = "In-app"
    WHATSAPP = "WhatsApp"
    ACCOUNT_MANAGER = "Account manager call"


class OfferType(str, Enum):
    DISCOUNT = "Discount"
    UPGRADE_TRIAL = "Plan upgrade trial"
    ONBOARDING = "Onboarding session"
    NONE = "No offer"


class CampaignStatus(str, Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"


class AssignmentGroup(str, Enum):
    TREATMENT = "treatment"
    HOLDOUT = "holdout"

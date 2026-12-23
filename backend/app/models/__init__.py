"""Importing this package registers every table with Base.metadata, which Alembic needs."""

from app.models.campaign import Campaign, CampaignAssignment, CampaignOutcome
from app.models.customer import Customer, CustomerFeature, Invoice, Payment, Subscription, UsageEvent
from app.models.dashboard import DashboardInsight, DashboardLayout
from app.models.organization import AuditLog, AuthCode, LoginEvent, OAuthAccount, Organization, PasswordHistory, User, UserSession
from app.models.prediction import ChurnPrediction, LtvPrediction, ModelRun

__all__ = [
    "AuditLog", "AuthCode", "Campaign", "CampaignAssignment", "CampaignOutcome", "ChurnPrediction", "Customer", "CustomerFeature", "DashboardInsight", "DashboardLayout",
    "Invoice", "LoginEvent", "LtvPrediction", "ModelRun", "OAuthAccount", "Organization", "PasswordHistory", "Payment", "Subscription", "UsageEvent", "User", "UserSession",
]

"""Importing this package registers every table with Base.metadata, which Alembic needs."""

from app.models.campaign import Campaign, CampaignAssignment, CampaignOutcome
from app.models.customer import Customer, CustomerFeature, Invoice, Payment, Subscription, UsageEvent
from app.models.organization import AuditLog, Organization, User, UserSession
from app.models.prediction import ChurnPrediction, LtvPrediction, ModelRun

__all__ = [
    "AuditLog", "Campaign", "CampaignAssignment", "CampaignOutcome", "ChurnPrediction", "Customer", "CustomerFeature",
    "Invoice", "LtvPrediction", "ModelRun", "Organization", "Payment", "Subscription", "UsageEvent", "User", "UserSession",
]

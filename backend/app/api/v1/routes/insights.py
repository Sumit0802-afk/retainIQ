from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_metrics, get_organization
from app.models import Organization
from app.schemas.common import DateRange
from app.schemas.misc import AppNotification, AssistantQuestion, AssistantReply, ModelInfo, Report
from app.services.analytics import Metrics
from app.services.ai_assistant import reply
from app.services.campaigns import list_campaigns
from app.services.models_info import list_models
from app.services.notifications import notifications
from app.services.reports import build_report

router = APIRouter(tags=["insights"])


@router.get("/reports/{report_id}", response_model=Report)
def report(report_id: Literal["analytics", "churn", "ltv", "revenue"], range: DateRange = "30d", metrics: Metrics = Depends(get_metrics)):
    return build_report(metrics, report_id, range)


@router.get("/models", response_model=list[ModelInfo])
def models(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)):
    """Deployed churn and LTV models. Empty until a model is trained."""
    return list_models(db, organization.id)


@router.get("/notifications", response_model=list[AppNotification])
def get_notifications(db: Session = Depends(get_db), organization: Organization = Depends(get_organization), metrics: Metrics = Depends(get_metrics)):
    return notifications(metrics, list_campaigns(db, organization.id))


@router.post("/assistant/messages", response_model=AssistantReply, response_model_exclude_none=True)
def ask(data: AssistantQuestion, db: Session = Depends(get_db), organization: Organization = Depends(get_organization), metrics: Metrics = Depends(get_metrics)):
    return reply(data.question, [turn.model_dump() for turn in data.history], metrics, list_campaigns(db, organization.id))

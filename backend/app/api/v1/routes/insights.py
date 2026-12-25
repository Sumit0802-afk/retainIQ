from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_metrics, get_organization, get_user, limited
from app.core.security import ai_company_limiter, ai_limiter, export_limiter
from app.models import Organization, User
from app.schemas.common import DateRange
from app.schemas.misc import AppNotification, AssistantQuestion, AssistantReply, ExportNote, ModelInfo, Report
from app.services.analytics import Metrics
from app.services.ai_assistant import reply
from app.services.audit import record as log
from app.services.campaigns import list_campaigns
from app.services.models_info import list_models
from app.services.notifications import notifications
from app.services.reports import build_report

router = APIRouter(tags=["insights"])
# The person's own limit is checked first, so one person can't use up the company's.
AI_LIMITS = [
    Depends(limited(ai_limiter, "You asked a lot of questions in a short time. Wait a few minutes, then try again.")),
    Depends(limited(ai_company_limiter, "Your company has used all of today's AI questions. Try again tomorrow.", per_company=True)),
]
ReportId = Literal["analytics", "churn", "ltv", "revenue"]


@router.get("/reports/{report_id}", response_model=Report)
def report(report_id: ReportId, range: DateRange = "30d", metrics: Metrics = Depends(get_metrics)):
    return build_report(metrics, report_id, range)


@router.get("/models", response_model=list[ModelInfo])
def models(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)):
    """Deployed churn and LTV models. Empty until a model is trained."""
    return list_models(db, organization.id)


@router.get("/notifications", response_model=list[AppNotification])
def get_notifications(db: Session = Depends(get_db), organization: Organization = Depends(get_organization), metrics: Metrics = Depends(get_metrics)):
    return notifications(metrics, list_campaigns(db, organization.id))


@router.post("/reports/{report_id}/exported", status_code=204, dependencies=[Depends(limited(export_limiter, "Too many downloads. Try again later."))])
def note_export(report_id: ReportId, data: ExportNote, db: Session = Depends(get_db), user: User = Depends(get_user)):
    """Adds a report's download to the audit log. The website makes the file from figures it already has, so it says when it does."""
    log(db, user.organization_id, user, "data.exported", "report", None, {"report": report_id, "format": data.format, "rows": data.rows})
    db.commit()
    return Response(status_code=204)


@router.post("/assistant/messages", response_model=AssistantReply, response_model_exclude_none=True, dependencies=AI_LIMITS)
def ask(data: AssistantQuestion, db: Session = Depends(get_db), organization: Organization = Depends(get_organization), metrics: Metrics = Depends(get_metrics)):
    return reply(data.question, [turn.model_dump() for turn in data.history], metrics, list_campaigns(db, organization.id))

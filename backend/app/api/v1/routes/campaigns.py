from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_editor, get_metrics, get_organization
from app.models import Customer, Organization, User
from app.schemas.campaign import CampaignInput, CampaignOut, CampaignStatusUpdate, OfferInput
from app.services import campaigns as service
from app.services.analytics import Metrics
from app.services.audit import record as log

router = APIRouter(tags=["campaigns"])


def _find(db: Session, organization: Organization, campaign_id: str):
    campaign = service.find_campaign(db, organization.id, campaign_id)
    if campaign is None:
        raise HTTPException(404, "Campaign not found.")
    return campaign


@router.get("/campaigns", response_model=list[CampaignOut])
def list_campaigns(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)):
    return service.list_campaigns(db, organization.id)


@router.post("/campaigns", response_model=CampaignOut, status_code=201)
def create_campaign(
    data: CampaignInput, db: Session = Depends(get_db), organization: Organization = Depends(get_organization),
    user: User = Depends(get_editor), metrics: Metrics = Depends(get_metrics),
):
    """Saves the campaign and its audience. No customer is contacted."""
    campaign = service.create_campaign(db, organization.id, user, data, metrics)
    db.commit()
    return service.get_campaign(db, campaign)


@router.get("/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: str, db: Session = Depends(get_db), organization: Organization = Depends(get_organization)):
    return service.get_campaign(db, _find(db, organization, campaign_id))


@router.patch("/campaigns/{campaign_id}", status_code=204)
def set_status(
    campaign_id: str, data: CampaignStatusUpdate, db: Session = Depends(get_db),
    organization: Organization = Depends(get_organization), user: User = Depends(get_editor),
):
    campaign = _find(db, organization, campaign_id)
    log(db, organization.id, user, "campaign.status_changed", "campaign", campaign.id, {"from": service.value(campaign.status), "to": data.status})
    campaign.status = data.status
    db.commit()
    return Response(status_code=204)


@router.delete("/campaigns/{campaign_id}", status_code=204)
def delete_campaign(
    campaign_id: str, db: Session = Depends(get_db), organization: Organization = Depends(get_organization), user: User = Depends(get_editor),
):
    campaign = _find(db, organization, campaign_id)
    log(db, organization.id, user, "campaign.deleted", "campaign", campaign.id, {"name": campaign.name})
    db.delete(campaign)
    db.commit()
    return Response(status_code=204)


@router.post("/offers", status_code=204)
def send_offer(
    data: OfferInput, db: Session = Depends(get_db), organization: Organization = Depends(get_organization), user: User = Depends(get_editor),
):
    """Records the offer. Nothing is sent to the customer yet."""
    customer = db.scalar(select(Customer).where(Customer.organization_id == organization.id, Customer.code == data.customer_id))
    if customer is None:
        raise HTTPException(404, "Customer not found.")
    if customer.cancelled_date is not None:
        raise HTTPException(409, "This customer has cancelled.")
    service.record_offer(db, organization.id, user, customer, data.offer, data.message)
    db.commit()
    return Response(status_code=204)

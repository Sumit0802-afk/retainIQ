"""Retention campaigns. Nothing here contacts a customer: no email, message or call is ever sent."""

import random
from collections import defaultdict
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditLog, Campaign, CampaignAssignment, CampaignOutcome, Customer, User
from app.schemas.campaign import CampaignInput
from app.services.analytics import Metrics


def _owners(session: Session, campaigns: list[Campaign]) -> dict[int, str]:
    ids = {c.created_by_id for c in campaigns if c.created_by_id}
    return dict(session.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all()) if ids else {}


def _audiences(session: Session, campaign_ids: list[int]) -> dict[int, int]:
    if not campaign_ids:
        return {}
    query = (
        select(CampaignAssignment.campaign_id, func.count())
        .where(CampaignAssignment.campaign_id.in_(campaign_ids))
        .group_by(CampaignAssignment.campaign_id)
    )
    return dict(session.execute(query).all())


def campaign_results(session: Session, campaign: Campaign) -> dict | None:
    """Measured results, or None until at least one customer has been contacted."""
    rows = session.execute(
        select(CampaignAssignment, CampaignOutcome)
        .outerjoin(CampaignOutcome, CampaignOutcome.assignment_id == CampaignAssignment.id)
        .where(CampaignAssignment.campaign_id == campaign.id)
    ).all()
    treated = [(a, o) for a, o in rows if value(a.assignment_group) == "treatment" and a.contacted_at is not None]
    if not treated:
        return None
    holdout = [(a, o) for a, o in rows if value(a.assignment_group) == "holdout"]

    def retention(group):
        measured = [o.retained for _, o in group if o is not None and o.retained is not None]
        return sum(measured) / len(measured) if measured else 0.0

    treated_rate, holdout_rate = retention(treated), retention(holdout)
    contacted = len(treated)
    retained = max(0, round(contacted * (treated_rate - holdout_rate)))
    kept_revenue = [float(o.revenue_after) for _, o in treated if o is not None and o.retained and o.revenue_after is not None]
    per_customer = sum(kept_revenue) / len(kept_revenue) if kept_revenue else 0.0

    weekly_contacted, weekly_accepted = defaultdict(int), defaultdict(int)
    start = datetime.combine(campaign.start_date, datetime.min.time())
    weeks = max(1, -(-(campaign.end_date - campaign.start_date).days // 7))
    week_of = lambda moment: min(weeks - 1, max(0, (moment.replace(tzinfo=None) - start).days // 7))
    for a, o in treated:
        weekly_contacted[week_of(a.contacted_at)] += 1
        if o is not None and o.accepted_at is not None:
            weekly_accepted[week_of(o.accepted_at)] += 1
    weekly, running_contacted, running_accepted = [], 0, 0
    for week in range(weeks):
        running_contacted += weekly_contacted[week]
        running_accepted += weekly_accepted[week]
        weekly.append({"label": f"Week {week + 1}", "contacted": running_contacted, "accepted": running_accepted})

    return {
        "contacted": contacted,
        "opened": sum(1 for _, o in treated if o is not None and o.opened_at is not None),
        "accepted": sum(1 for _, o in treated if o is not None and o.accepted_at is not None),
        "retained": retained,
        "treated_retention": treated_rate,
        "holdout_retention": holdout_rate,
        "revenue_retained": retained * per_customer,
        "spend": sum(float(o.cost) for _, o in treated if o is not None),
        "weekly": weekly,
    }


def value(item) -> str:
    """Enum columns hold plain strings until the row is read back from the database."""
    return getattr(item, "value", item)


def to_out(session: Session, campaign: Campaign, owners: dict[int, str], audiences: dict[int, int]) -> dict:
    return {
        "id": str(campaign.id),
        "name": campaign.name,
        "segment": value(campaign.segment),
        "channel": value(campaign.channel),
        "offer": value(campaign.offer),
        "discount_percent": campaign.discount_percent,
        "message": campaign.message,
        "status": value(campaign.status),
        "start_date": campaign.start_date.isoformat(),
        "end_date": campaign.end_date.isoformat(),
        "audience": audiences.get(campaign.id, 0),
        "holdout_percent": campaign.holdout_percent,
        "owner": owners.get(campaign.created_by_id, "Unknown"),
        "results": campaign_results(session, campaign),
    }


def list_campaigns(session: Session, organization_id: int) -> list[dict]:
    campaigns = list(session.scalars(
        select(Campaign).where(Campaign.organization_id == organization_id).order_by(Campaign.start_date.desc(), Campaign.id.desc())
    ))
    owners, audiences = _owners(session, campaigns), _audiences(session, [c.id for c in campaigns])
    return [to_out(session, c, owners, audiences) for c in campaigns]


def find_campaign(session: Session, organization_id: int, campaign_id: str) -> Campaign | None:
    # 18 digits always fit the database's number type.
    if not (campaign_id.isascii() and campaign_id.isdigit() and len(campaign_id) <= 18):
        return None
    return session.scalar(select(Campaign).where(Campaign.id == int(campaign_id), Campaign.organization_id == organization_id))


def get_campaign(session: Session, campaign: Campaign) -> dict:
    return to_out(session, campaign, _owners(session, [campaign]), _audiences(session, [campaign.id]))


def create_campaign(session: Session, organization_id: int, user: User | None, data: CampaignInput, metrics: Metrics) -> Campaign:
    campaign = Campaign(
        organization_id=organization_id, created_by_id=user.id if user else None, name=data.name, segment=data.segment,
        channel=data.channel, offer=data.offer, discount_percent=data.discount_percent, holdout_percent=data.holdout_percent,
        message=data.message, status=data.status, start_date=data.start_date, end_date=data.end_date,
    )
    session.add(campaign)
    session.flush()

    # The audience is fixed when the campaign is created. A random share is held back for comparison.
    members = sorted(metrics.segment_members(data.segment), key=lambda c: c.id)
    rng = random.Random(campaign.id)
    session.add_all(
        CampaignAssignment(
            campaign_id=campaign.id, customer_id=c.db_id,
            assignment_group="holdout" if rng.random() * 100 < data.holdout_percent else "treatment",
        )
        for c in members
    )
    log(session, organization_id, user, "campaign.created", "campaign", campaign.id, {"name": data.name, "audience": len(members)})
    return campaign


def log(session: Session, organization_id: int, user: User | None, action: str, entity_type: str, entity_id: int | None, changes: dict) -> None:
    session.add(AuditLog(organization_id=organization_id, user_id=user.id if user else None, action=action,
                         entity_type=entity_type, entity_id=entity_id, changes=changes))


def record_offer(session: Session, organization_id: int, user: User | None, customer: Customer, offer: str, message: str) -> None:
    """Keeps a record of the offer. Sending it to the customer is not built yet."""
    log(session, organization_id, user, "offer.recorded", "customer", customer.id, {"offer": offer, "message": message, "sent": False})

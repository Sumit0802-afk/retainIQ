from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Organization, User
from app.services.analytics import Metrics
from app.services.snapshot import get_snapshot


def get_organization(db: Session = Depends(get_db)) -> Organization:
    """Until login exists, every request works in one workspace, set by ORGANIZATION_SLUG."""
    organization = db.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
    if organization is None:
        raise HTTPException(503, f"The workspace '{settings.organization_slug}' doesn't exist. Run: python -m scripts.seed")
    return organization


def get_user(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)) -> User | None:
    """Stands in for the signed-in user: the workspace's first admin."""
    return db.scalar(select(User).where(User.organization_id == organization.id).order_by(User.role != "admin", User.id))


_metrics: dict[int, tuple[object, Metrics]] = {}


def get_metrics(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)) -> Metrics:
    snapshot = get_snapshot(db, organization.id)
    cached = _metrics.get(organization.id)
    if cached is None or cached[0] is not snapshot:
        cached = (snapshot, Metrics(snapshot))
        _metrics[organization.id] = cached
    return cached[1]

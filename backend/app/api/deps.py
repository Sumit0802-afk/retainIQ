from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Organization, User
from app.services.analytics import Metrics
from app.services.auth import user_for_token
from app.services.snapshot import get_snapshot


SESSION_COOKIE = "retainiq_session"


def get_user(db: Session = Depends(get_db), token: str | None = Cookie(None, alias=SESSION_COOKIE)) -> User:
    """The signed-in user. Every request that needs data goes through here."""
    user = user_for_token(db, token) if token else None
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    return user


def get_organization(db: Session = Depends(get_db), user: User = Depends(get_user)) -> Organization:
    """The signed-in user's company. It comes from their account, never from the request, so nobody can ask for another company's data."""
    return db.get_one(Organization, user.organization_id)


_metrics: dict[int, tuple[object, Metrics]] = {}


def get_metrics(db: Session = Depends(get_db), organization: Organization = Depends(get_organization)) -> Metrics:
    snapshot = get_snapshot(db, organization.id)
    cached = _metrics.get(organization.id)
    if cached is None or cached[0] is not snapshot:
        cached = (snapshot, Metrics(snapshot))
        _metrics[organization.id] = cached
    return cached[1]

from collections.abc import Callable, Iterator

from fastapi import Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import Limiter
from app.core.visitor import visitor_address
from app.db.session import get_db
from app.db.tenancy import company
from app.models import Organization, User
from app.services import audit
from app.services import auth as service
from app.services.analytics import Metrics
from app.services.auth import Visitor, device_name
from app.services.snapshot import get_snapshot


SESSION_COOKIE = "retainiq_session"


def get_visitor(request: Request) -> Visitor:
    return Visitor(device_name(request.headers.get("user-agent", "")), visitor_address(request.headers, request.client.host if request.client else None))


def set_cookie(response: Response, name: str, value: str, max_age: int | None, path: str = "/") -> None:
    # HttpOnly keeps the value away from JavaScript. Lax stops other websites from using it in their own requests.
    response.set_cookie(name, value, max_age=max_age, httponly=True, samesite="lax", secure=settings.app_env == "production", path=path)


def get_user(
    request: Request, response: Response, db: Session = Depends(get_db), visitor: Visitor = Depends(get_visitor),
    token: str | None = Cookie(None, alias=SESSION_COOKIE),
) -> Iterator[User]:
    """The signed-in user. Every request that needs data goes through here, and can then reach only that user's company."""
    db.info[audit.VISITOR] = visitor
    user = service.user_for_token(db, token) if token else None
    if user is None:
        raise HTTPException(401, "Sign in to continue.")
    # Only while reading, because a change may use the token itself.
    if request.method == "GET" and (renewed := service.renew_token(db, token)):
        set_cookie(response, SESSION_COOKIE, *renewed)
    with company(db, user.organization_id):
        yield user


def limited(limiter: Limiter, message: str, per_company: bool = False) -> Callable:
    """A dependency that allows each person, or each company, only so many of these requests."""

    def check(user: User = Depends(get_user)) -> None:
        key = (str(user.organization_id if per_company else user.id),)
        if not limiter.allow(key):
            audit.notice("limit.reached", user_id=user.id, company_id=user.organization_id)
            raise HTTPException(429, message, headers={"Retry-After": str(limiter.retry_after(key))})

    return check


def get_editor(user: User = Depends(get_user)) -> User:
    """For anything that changes data. Viewers can only look."""
    if user.role == "viewer":
        raise HTTPException(403, "Your account can view data but not change it.")
    return user


def get_admin(user: User = Depends(get_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Only an admin can change this.")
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

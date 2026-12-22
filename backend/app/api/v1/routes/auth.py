from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, get_db, get_organization, get_user
from app.core.config import settings
from app.core.security import login_limiter
from app.models import Organization, User
from app.schemas.auth import Account, LoginInput, OrganizationUpdate, ProfileUpdate
from app.services import auth as service
from app.services.campaigns import log, value

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=Account)
def login(data: LoginInput, request: Request, response: Response, db: Session = Depends(get_db)):
    key = (request.client.host if request.client else "", data.email.lower())
    if login_limiter.is_blocked(key):
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    user = service.check_login(db, data.email, data.password)
    if user is None:
        login_limiter.record_failure(key)
        # The same message for both cases, so nobody can find out which emails have an account.
        raise HTTPException(401, "Wrong email or password.")
    login_limiter.clear(key)
    token = service.start_session(db, user)
    db.commit()
    # HttpOnly keeps the token away from JavaScript. Lax stops other websites from using it in their own requests.
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.session_days * 86400, httponly=True, samesite="lax",
                        secure=settings.app_env == "production", path="/")
    return service.account(db, user)


@router.post("/logout", status_code=204)
def logout(db: Session = Depends(get_db), token: str | None = Cookie(None, alias=SESSION_COOKIE)):
    if token:
        service.end_session(db, token)
        db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=Account)
def me(db: Session = Depends(get_db), user: User = Depends(get_user)):
    return service.account(db, user)


@router.patch("/me", response_model=Account)
def update_profile(data: ProfileUpdate, db: Session = Depends(get_db), user: User = Depends(get_user)):
    user.full_name, user.phone = data.name, data.phone or None
    db.commit()
    return service.account(db, user)


@router.patch("/organization", response_model=Account)
def update_organization(
    data: OrganizationUpdate, db: Session = Depends(get_db), user: User = Depends(get_user),
    organization: Organization = Depends(get_organization),
):
    if value(user.role) != "admin":
        raise HTTPException(403, "Only an admin can change the organization.")
    organization.name, organization.website, organization.timezone = data.name, data.website or None, data.timezone
    organization.industry, organization.company_size = data.industry or None, data.size or None
    log(db, organization.id, user, "organization.updated", "organization", organization.id, data.model_dump())
    db.commit()
    return service.account(db, user)

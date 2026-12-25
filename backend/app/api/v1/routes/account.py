"""The signed-in person's own account: profile, password, devices and two-step login."""

from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Query
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, get_admin, get_db, get_organization, get_user
from app.core.security import hash_token, login_limiter, new_token, new_totp_secret, verify_password
from app.models import AuditLog, LoginEvent, Organization, User, UserSession
from app.models.enums import CodePurpose
from app.schemas.auth import (
    Account, AuditPage, Code, LoginEventOut, OrganizationUpdate, PasswordChange, PasswordConfirm, ProfileUpdate, RecoveryCodes, SessionOut, TwoFactorSetup,
)
from app.schemas.common import CamelModel
from app.services import auth as service
from app.services import codes, mailer
from app.services.audit import record as log

router = APIRouter(prefix="/auth", tags=["account"])


class CodeOnly(CamelModel):
    code: Code


def confirm_password(db: Session, user: User, password: str) -> None:
    """Asked again before a change to security, in case someone else is at the keyboard."""
    key = ("confirm", str(user.id))
    if login_limiter.is_blocked(key):
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    # People who only use Google or GitHub have no password. With two-step login on, they give a code from the app instead.
    if user.password_hash:
        correct = verify_password(password, user.password_hash)
    else:
        correct = user.totp_enabled_at is None or service.check_two_factor(db, user, password)
    if not correct:
        login_limiter.record(key)
        log(db, user.organization_id, user, "password.confirmation_failed", "user", user.id)
        db.commit()
        raise HTTPException(400, "That isn't right. Check it and try again.")
    login_limiter.clear(key)


def tell(tasks: BackgroundTasks, user: User, what: str) -> None:
    tasks.add_task(mailer.send_email_later, user.email, "Your RetainIQ security settings changed", f"Hi {user.full_name},\n\n{what}\n\nIf this wasn't you, reset your password now.")


@router.get("/me", response_model=Account)
def me(db: Session = Depends(get_db), user: User = Depends(get_user)):
    return service.account(db, user)


@router.patch("/me", response_model=Account)
def update_profile(data: ProfileUpdate, db: Session = Depends(get_db), user: User = Depends(get_user)):
    phone = (service.normal_phone(data.phone) or data.phone) if data.phone else None
    changed = [name for name, new, old in (("name", data.name, user.full_name), ("phone", phone, user.phone)) if new != old]
    if phone != user.phone:
        user.phone, user.phone_verified_at = phone, None
    user.full_name = data.name
    if changed:
        log(db, user.organization_id, user, "profile.updated", "user", user.id, {"fields": changed})
    db.commit()
    return service.account(db, user)


@router.patch("/organization", response_model=Account)
def update_organization(
    data: OrganizationUpdate, db: Session = Depends(get_db), user: User = Depends(get_admin),
    organization: Organization = Depends(get_organization),
):
    organization.name, organization.website, organization.timezone = data.name, data.website or None, data.timezone
    organization.industry, organization.company_size = data.industry or None, data.size or None
    log(db, organization.id, user, "organization.updated", "organization", organization.id, data.model_dump())
    db.commit()
    return service.account(db, user)


@router.post("/password", status_code=204)
def change_password(data: PasswordChange, tasks: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_user), token: str = Cookie(alias=SESSION_COOKIE)):
    """Signs out every other device, and keeps this one."""
    confirm_password(db, user, data.current)
    service.require_strong_password(user.email, user.username, data.password)
    if service.was_used_before(db, user, data.password):
        raise HTTPException(400, "You used this password before. Choose a new one.")
    service.set_password(db, user, data.password, keep_token=token)
    log(db, user.organization_id, user, "password.changed", "user", user.id)
    db.commit()
    tell(tasks, user, "Your password was changed, and your other devices were signed out.")


# Devices

@router.get("/sessions", response_model=list[SessionOut])
def sessions(db: Session = Depends(get_db), user: User = Depends(get_user), token: str = Cookie(alias=SESSION_COOKIE)):
    rows = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at > service.now(), UserSession.needs_two_factor.is_(False)).order_by(UserSession.last_seen_at.desc()))
    return [{"id": r.id, "device": r.device, "ip_address": r.ip_address, "created_at": r.created_at, "last_seen_at": r.last_seen_at, "current": hash_token(token) in (r.token_hash, r.previous_token_hash)} for r in rows]


@router.delete("/sessions/{session_id}", status_code=204)
def end_one_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_user)):
    if not db.execute(delete(UserSession).where(UserSession.id == session_id, UserSession.user_id == user.id)).rowcount:
        raise HTTPException(404, "This device is already signed out.")
    log(db, user.organization_id, user, "session.revoked", "session", session_id)
    db.commit()


@router.post("/sessions/end-others", status_code=204)
def end_other_sessions(db: Session = Depends(get_db), user: User = Depends(get_user), token: str = Cookie(alias=SESSION_COOKIE)):
    service.end_all_sessions(db, user, keep_token=token)
    log(db, user.organization_id, user, "session.others_revoked", "user", user.id)
    db.commit()


@router.get("/activity", response_model=list[LoginEventOut])
def activity(db: Session = Depends(get_db), user: User = Depends(get_user)):
    rows = db.scalars(select(LoginEvent).where(LoginEvent.user_id == user.id).order_by(LoginEvent.id.desc()).limit(20))
    return [{"id": r.id, "succeeded": r.succeeded, "method": r.method, "device": r.device, "ip_address": r.ip_address, "warning": r.warning, "created_at": r.created_at} for r in rows]


# Two-step login

@router.post("/two-factor/setup", response_model=TwoFactorSetup)
def set_up_two_factor(data: PasswordConfirm, db: Session = Depends(get_db), user: User = Depends(get_user)):
    """Makes the secret for the authenticator app. Nothing changes until a code from the app is confirmed."""
    confirm_password(db, user, data.password)
    if user.totp_enabled_at is not None:
        raise HTTPException(409, "Two-step login is already on.")
    user.totp_secret, user.totp_last_step = new_totp_secret(), None
    db.commit()
    label = quote(f"RetainIQ:{user.email}")
    return {"secret": user.totp_secret, "uri": f"otpauth://totp/{label}?secret={user.totp_secret}&issuer=RetainIQ"}


@router.post("/two-factor/enable", response_model=RecoveryCodes)
def enable_two_factor(data: CodeOnly, tasks: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_user)):
    if user.totp_secret is None or user.totp_enabled_at is not None or not service.check_two_factor(db, user, data.code):
        raise HTTPException(400, "That code isn't right. Check it and try again.")
    recovery = [new_token()[:10].lower().replace("-", "x").replace("_", "y") for _ in range(8)]
    user.totp_enabled_at, user.recovery_codes = service.now(), [hash_token(c) for c in recovery]
    log(db, user.organization_id, user, "two_factor.enabled", "user", user.id)
    db.commit()
    tell(tasks, user, "Two-step login was turned on.")
    return {"codes": [f"{c[:5]}-{c[5:]}" for c in recovery]}


@router.post("/two-factor/disable", status_code=204)
def disable_two_factor(data: PasswordConfirm, tasks: BackgroundTasks, db: Session = Depends(get_db), user: User = Depends(get_user)):
    confirm_password(db, user, data.password)
    user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
    user.recovery_codes = []
    log(db, user.organization_id, user, "two_factor.disabled", "user", user.id)
    db.commit()
    tell(tasks, user, "Two-step login was turned off.")


# Mobile number

@router.post("/phone/code", status_code=204)
def send_phone_code(db: Session = Depends(get_db), user: User = Depends(get_user)):
    if not mailer.sms_ready():
        raise HTTPException(503, "Text messages aren't set up on this server yet.")
    if not user.phone or not user.phone.startswith("+"):
        raise HTTPException(400, "Save your mobile number with its country code first.")
    if not codes.may_send(db, user, CodePurpose.VERIFY_PHONE):
        raise HTTPException(429, "Wait a minute before asking for another code.")
    code, _ = codes.create_code(db, user, CodePurpose.VERIFY_PHONE)
    db.commit()
    try:
        mailer.send_sms(user.phone, f"Your RetainIQ code is {code}. It works for 10 minutes. Never share it.")
    except mailer.DeliveryError as error:
        raise HTTPException(502, str(error)) from error


@router.post("/phone/verify", response_model=Account)
def verify_phone(data: CodeOnly, db: Session = Depends(get_db), user: User = Depends(get_user)):
    codes.check_code(db, user, CodePurpose.VERIFY_PHONE, data.code)
    user.phone_verified_at = service.now()
    db.commit()
    return service.account(db, user)


# The company's audit log

@router.get("/audit", response_model=AuditPage)
def audit_log(
    action: str | None = Query(None, max_length=80, pattern=r"^[a-z_.]+$"), page: int = Query(1, ge=1, le=10_000), page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db), admin: User = Depends(get_admin),
):
    """Who did what in this company, newest first. `action` can be a whole action or its first part, such as `login`."""
    mine = [AuditLog.organization_id == admin.organization_id]
    if action:
        mine.append((AuditLog.action == action) | AuditLog.action.startswith(f"{action}.", autoescape=True))
    rows = db.execute(select(AuditLog, User.full_name).outerjoin(User, User.id == AuditLog.user_id).where(*mine).order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size))
    return {
        "total": db.scalar(select(func.count()).select_from(AuditLog).where(*mine)),
        "rows": [{"id": r.id, "at": r.created_at, "action": r.action, "person": name, "entity_type": r.entity_type, "entity_id": r.entity_id, "details": r.changes, "ip_address": r.ip_address, "device": r.device} for r, name in rows],
    }

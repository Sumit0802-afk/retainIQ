"""Everything that happens before someone is signed in: signup, codes, login and password reset."""

import json
import logging

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, get_db, get_visitor, set_cookie
from app.core.config import settings
from app.core.security import account_limiter, address_limiter, login_limiter, new_token, request_limiter, two_factor_limiter
from app.models import User
from app.models.enums import CodePurpose
from app.schemas.auth import (
    AuthOptions, CodeLogin, CodeSent, ContactChange, EmailCode, EmailInput, LoginInput, LoginResult, ResetCheck, ResetInput, ResetToken,
    SignupInput, TwoFactorInput, Username,
)
from app.services import auth as service
from app.services import audit, codes, mailer, oauth
from app.services.auth import Visitor
from app.services.email_template import new_password_advice

logger = logging.getLogger("uvicorn.error")

OAUTH_COOKIE = "retainiq_oauth"
LOCKED = "Too many wrong attempts, so this account is locked. Try again in 15 minutes."


def note_visitor(db: Session = Depends(get_db), visitor: Visitor = Depends(get_visitor)) -> None:
    """For the audit log."""
    db.info[audit.VISITOR] = visitor


router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(note_visitor)])


def slow_down(visitor: Visitor = Depends(get_visitor)) -> None:
    """Stops one address from trying out many emails, usernames or codes."""
    if not request_limiter.allow((visitor.ip_address or "",)):
        audit.notice("limit.reached", visitor)
        raise HTTPException(429, "Too many requests. Try again in 15 minutes.")


def require_email() -> None:
    if mailer.email_delivery() == "off":
        raise HTTPException(503, "This server can't send emails yet, so codes don't work. Ask the person who runs RetainIQ to set up email.")


def sent(email: str, token: str | None = None) -> CodeSent:
    return CodeSent(email=email, token=token, expires_in=int(codes.LIFETIME.total_seconds()), resend_in=int(codes.RESEND_AFTER.total_seconds()))


def send_now(db: Session, user: User, purpose: CodePurpose) -> CodeSent:
    """For signup, where a failed email must be shown straight away."""
    code, token = codes.create_code(db, user, purpose)
    db.commit()
    try:
        mailer.send_email(user.email, *codes.message_for(purpose, user.full_name, code, token))
    except mailer.DeliveryError as error:
        codes.withdraw(db, user, purpose)
        db.commit()
        raise HTTPException(502, str(error)) from error
    return sent(user.email, token)


def send_quietly(db: Session, user: User | None, email: str, purpose: CodePurpose, tasks: BackgroundTasks) -> CodeSent:
    """The answer is the same whether or not the email has an account."""
    if user is not None and codes.may_send(db, user, purpose):
        code, token = codes.create_code(db, user, purpose)
        db.commit()
        tasks.add_task(mailer.send_email_later, user.email, *codes.message_for(purpose, user.full_name, code, token))
    elif user is None and settings.app_env != "production":
        logger.warning("No code was sent, because no account uses the email that was entered.")
    return sent(email)


def send_after_password(db: Session, user: User) -> CodeSent:
    # The email login's code, so /login/code/check finishes both.
    if codes.has_fresh_code(db, user, CodePurpose.LOGIN):
        return sent(user.email)
    # A code that was just used doesn't count as a pause, or signing out and in again would fail.
    if not codes.may_send(db, user, CodePurpose.LOGIN, new_address=True, per_hour=codes.MAX_PER_HOUR_WITH_PASSWORD):
        raise HTTPException(429, "Too many codes. Wait a while, then try again.")
    send_now(db, user, CodePurpose.LOGIN)
    return sent(user.email)


def open_session(db: Session, user: User, visitor: Visitor, method: str, remember: bool, response: Response, tasks: BackgroundTasks) -> LoginResult:
    """The last step of every way to sign in."""
    if user.totp_enabled_at is not None and method != "two_factor":
        token = service.start_session(db, user, visitor, remember=remember, needs_two_factor=True)
        db.commit()
        set_cookie(response, SESSION_COOKIE, token, service.TWO_FACTOR_MINUTES * 60)
        return LoginResult(step="two_factor")
    warning = service.record_login(db, user, visitor, method, True)
    token = service.start_session(db, user, visitor, remember=remember)
    db.commit()
    set_cookie(response, SESSION_COOKIE, token, settings.session_days * 86400 if remember else None)
    if warning and mailer.email_delivery() != "off":
        reason = "from a new device" if warning == "new_device" else "after several wrong passwords"
        tasks.add_task(mailer.send_email_later, user.email, "New sign-in to RetainIQ", (
            f"Hi {user.full_name},\n\nSomeone signed in to your account {reason}: {visitor.device}, address {visitor.ip_address or 'unknown'}.\n\n"
            f"If this was you, there is nothing to do. If not, {new_password_advice()}"))
    return LoginResult(step="done", account=service.account(db, user))


@router.get("/options", response_model=AuthOptions)
def options():
    return AuthOptions(google=oauth.credentials("google") is not None, github=oauth.credentials("github") is not None, sms=mailer.sms_ready(), email=mailer.email_delivery())


# Signup

@router.get("/username", dependencies=[Depends(slow_down)])
def username_available(username: Username = Query(), db: Session = Depends(get_db)) -> dict[str, bool]:
    return {"available": service.username_is_free(db, username)}


@router.post("/signup", response_model=CodeSent, status_code=201, dependencies=[Depends(slow_down), Depends(require_email)])
def signup(data: SignupInput, db: Session = Depends(get_db)):
    service.require_strong_password(data.email, data.username, data.password)
    if not service.discard_unverified(db, service.find_user(db, data.email)):
        raise HTTPException(409, {"field": "email", "message": "This email already has an account. Sign in instead."})
    if not service.username_is_free(db, data.username):
        raise HTTPException(409, {"field": "username", "message": "This username is taken. Try another one."})
    service.discard_unverified(db, service.find_username(db, data.username))
    try:
        user = service.new_account(db, name=data.name, email=data.email, username=data.username, phone=data.phone, password=data.password)
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Someone just took this email or username. Try again.") from error
    return send_now(db, user, CodePurpose.VERIFY_EMAIL)


@router.post("/signup/contact", response_model=CodeSent, dependencies=[Depends(slow_down), Depends(require_email)])
def change_contact(data: ContactChange, db: Session = Depends(get_db)):
    """Corrects a mistyped email or mobile number before the account is confirmed."""
    row = codes.find_token(db, CodePurpose.VERIFY_EMAIL, data.token)
    user = db.get(User, row.user_id) if row else None
    if user is None or user.email_verified_at is not None:
        raise HTTPException(400, "This signup has expired. Create the account again.")
    other = service.find_user(db, data.email)
    if other is not None and other.id != user.id and not service.discard_unverified(db, other):
        raise HTTPException(409, "This email already has an account. Sign in instead.")
    if not codes.may_send(db, user, CodePurpose.VERIFY_EMAIL, new_address=data.email.lower() != user.email):
        raise HTTPException(429, "Too many codes. Wait a while, then try again.")
    user.email = data.email.lower()
    if data.phone:
        user.phone = data.phone
    return send_now(db, user, CodePurpose.VERIFY_EMAIL)


@router.post("/verify-email", status_code=204, dependencies=[Depends(slow_down)])
def verify_email(data: EmailCode, db: Session = Depends(get_db)):
    user = service.find_user(db, data.email)
    codes.check_code(db, user, CodePurpose.VERIFY_EMAIL, data.code)
    user.email_verified_at = codes.now()
    audit.record(db, user.organization_id, user, "account.created", "user", user.id)
    db.commit()


@router.post("/verify-email/resend", response_model=CodeSent, dependencies=[Depends(slow_down), Depends(require_email)])
def resend_verification(data: EmailInput, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = service.find_user(db, data.email)
    return send_quietly(db, user if user and user.email_verified_at is None else None, data.email, CodePurpose.VERIFY_EMAIL, tasks)


# Login

@router.post("/login", response_model=LoginResult)
def login(data: LoginInput, response: Response, tasks: BackgroundTasks, db: Session = Depends(get_db), visitor: Visitor = Depends(get_visitor)):
    name = service.normal_phone(data.identifier) or data.identifier.lower()
    here, anywhere, address = (visitor.ip_address or "", name), (name,), (visitor.ip_address or "",)
    if login_limiter.is_blocked(here) or account_limiter.is_blocked(anywhere) or service.is_under_attack(db, service.candidates(db, data.identifier)):
        audit.notice("login.locked", visitor)
        raise HTTPException(429, LOCKED)
    if address_limiter.is_blocked(address):
        audit.notice("login.address_blocked", visitor)
        raise HTTPException(429, "Too many wrong attempts from your network. Try again in 15 minutes.")
    user, people = service.check_login(db, data.identifier, data.password)
    if user is None:
        login_limiter.record(here)
        account_limiter.record(anywhere)
        address_limiter.record(address)
        if not people:
            audit.notice("login.failed_unknown_account", visitor)
        for person in people:
            service.record_login(db, person, visitor, "password", False)
        db.commit()
        # The same message for both cases, so nobody can find out which accounts exist.
        raise HTTPException(401, "Wrong login or password.")
    login_limiter.clear(here)
    if user.email_verified_at is None:
        require_email()
        if codes.may_send(db, user, CodePurpose.VERIFY_EMAIL):
            return LoginResult(step="verify_email", verify=send_now(db, user, CodePurpose.VERIFY_EMAIL))
        return LoginResult(step="verify_email", verify=sent(user.email))
    if settings.login_email_code and user.totp_enabled_at is None and codes.can_receive(user) and mailer.email_delivery() != "off":
        return LoginResult(step="email_code", verify=send_after_password(db, user))
    return open_session(db, user, visitor, "password", data.remember, response, tasks)


@router.post("/login/code", response_model=CodeSent, dependencies=[Depends(slow_down), Depends(require_email)])
def send_login_code(data: EmailInput, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = service.find_user(db, data.email)
    return send_quietly(db, user if user and user.is_active and user.email_verified_at else None, data.email, CodePurpose.LOGIN, tasks)


@router.post("/login/code/check", response_model=LoginResult, dependencies=[Depends(slow_down)])
def login_with_code(data: CodeLogin, response: Response, tasks: BackgroundTasks, db: Session = Depends(get_db), visitor: Visitor = Depends(get_visitor)):
    user = service.find_user(db, data.email)
    codes.check_code(db, user, CodePurpose.LOGIN, data.code)
    if not user.is_active:
        raise HTTPException(400, "That code isn't right. Check it and try again.")
    return open_session(db, user, visitor, "email_code", data.remember, response, tasks)


@router.post("/login/two-factor", response_model=LoginResult)
def login_two_factor(
    data: TwoFactorInput, response: Response, tasks: BackgroundTasks, db: Session = Depends(get_db), visitor: Visitor = Depends(get_visitor),
    token: str | None = Cookie(None, alias=SESSION_COOKIE),
):
    waiting = service.find_session(db, token) if token else None
    user = service.user_for_token(db, token, needs_two_factor=True) if token else None
    if user is None or waiting is None:
        raise HTTPException(401, "This took too long. Sign in again.")
    if two_factor_limiter.is_blocked((str(user.id),)):
        raise HTTPException(429, LOCKED)
    if not service.check_two_factor(db, user, data.code):
        two_factor_limiter.record((str(user.id),))
        service.record_login(db, user, visitor, "two_factor", False)
        db.commit()
        raise HTTPException(400, "That code isn't right. Check it and try again.")
    two_factor_limiter.clear((str(user.id),))
    remember = waiting.remember
    service.end_session(db, token)
    return open_session(db, user, visitor, "two_factor", remember, response, tasks)


@router.post("/logout", status_code=204)
def logout(db: Session = Depends(get_db), token: str | None = Cookie(None, alias=SESSION_COOKIE)):
    if token:
        session = service.find_session(db, token)
        if session is not None:
            user = db.get_one(User, session.user_id)
            audit.record(db, user.organization_id, user, "logout", "session", session.id)
        service.end_session(db, token)
        db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


# Forgotten passwords

@router.post("/password/forgot", response_model=CodeSent, dependencies=[Depends(slow_down), Depends(require_email)])
def forgot_password(data: EmailInput, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = service.find_user(db, data.email)
    return send_quietly(db, user if user and user.is_active and user.email_verified_at else None, data.email, CodePurpose.RESET_PASSWORD, tasks)


@router.post("/password/check", response_model=ResetToken, dependencies=[Depends(slow_down)])
def check_reset(data: ResetCheck, db: Session = Depends(get_db)):
    """Proves the person owns the email, by link or by code, and lets them choose a new password."""
    if data.token:
        if codes.find_token(db, CodePurpose.RESET_PASSWORD, data.token) is None:
            raise HTTPException(400, "This link has expired or was already used. Ask for a new one.")
        return ResetToken(token=data.token)
    if not data.email or not data.code:
        raise HTTPException(422, "Send the email and code, or the link's token.")
    user = service.find_user(db, data.email)
    codes.check_code(db, user, CodePurpose.RESET_PASSWORD, data.code)
    _, token = codes.create_code(db, user, CodePurpose.RESET_PASSWORD)
    db.commit()
    return ResetToken(token=token)


@router.post("/password/reset", status_code=204, dependencies=[Depends(slow_down)])
def reset_password(data: ResetInput, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    row = codes.find_token(db, CodePurpose.RESET_PASSWORD, data.token)
    user = db.get(User, row.user_id) if row else None
    if row is None or user is None:
        raise HTTPException(400, "This took too long. Ask for a new code.")
    service.require_strong_password(user.email, user.username, data.password)
    if service.was_used_before(db, user, data.password):
        raise HTTPException(400, "You used this password before. Choose a new one.")
    service.set_password(db, user, data.password)
    row.used_at = codes.now()
    audit.record(db, user.organization_id, user, "password.reset", "user", user.id)
    db.commit()
    tasks.add_task(mailer.send_email_later, user.email, "Your RetainIQ password was changed", (
        f"Hi {user.full_name},\n\nYour password was changed, and every device was signed out.\n\nIf this wasn't you, {new_password_advice()}"))


# Google and GitHub

@router.get("/oauth/{provider}", include_in_schema=False)
def oauth_start(provider: str):
    keys = oauth.credentials(provider) if provider in oauth.PROVIDERS else None
    if keys is None:
        raise HTTPException(404, "This way to sign in isn't set up.")
    state, verifier = new_token(), new_token() + new_token()
    response = RedirectResponse(oauth.authorize_url(provider, keys[0], state, verifier), status_code=303)
    set_cookie(response, OAUTH_COOKIE, json.dumps({"state": state, "verifier": verifier, "provider": provider}).replace('"', "'"), 600, "/api/v1/auth/oauth")
    return response


@router.get("/oauth/{provider}/callback", include_in_schema=False)
def oauth_callback(
    provider: str, tasks: BackgroundTasks, code: str | None = None, state: str | None = None, db: Session = Depends(get_db),
    visitor: Visitor = Depends(get_visitor), saved: str | None = Cookie(None, alias=OAUTH_COOKIE),
):
    def back(path: str) -> RedirectResponse:
        response = RedirectResponse(f"{settings.website_url}{path}", status_code=303, background=tasks)
        response.delete_cookie(OAUTH_COOKIE, path="/api/v1/auth/oauth")
        return response

    try:
        started = json.loads((saved or "{}").replace("'", '"'))
    except ValueError:
        started = {}
    # The state proves that this browser started the sign-in, so nobody can be signed in to someone else's account.
    if not code or not state or started.get("state") != state or started.get("provider") != provider or oauth.credentials(provider) is None:
        return back("/login?error=cancelled")
    try:
        user = oauth.user_for_person(db, provider, oauth.fetch_person(provider, code, started["verifier"]))
    except oauth.OAuthError as error:
        db.rollback()
        return back(f"/login?error={error}")
    if not user.is_active:
        db.rollback()
        return back("/login?error=failed")
    response = back("/dashboard")
    result = open_session(db, user, visitor, provider, True, response, tasks)
    if result.step == "two_factor":
        response.headers["location"] = f"{settings.website_url}/login?step=two-factor"
    return response

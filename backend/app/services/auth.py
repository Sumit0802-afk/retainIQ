"""Accounts, passwords and sessions. The browser holds a random token, and the database holds only its hash."""

import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    hash_password, hash_token, matching_totp_step, new_token, password_problems, verify_password,
)
from app.models import Customer, LoginEvent, Organization, PasswordHistory, User, UserSession
from app.models.enums import UserRole

DEFAULT_COUNTRY_CODE = "+91"
REMEMBERED_PASSWORDS = 5
UNVERIFIED_LIFETIME = timedelta(hours=24)
TWO_FACTOR_MINUTES = 10


def now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Visitor:
    """The browser behind a request."""

    device: str
    ip_address: str | None


def device_name(user_agent: str) -> str:
    """A short name such as "Chrome on Windows". Browsers can lie, so this is only for display and alerts."""
    browsers = (("Edg", "Edge"), ("OPR", "Opera"), ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari"))
    systems = (("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Mac OS", "Mac"), ("Linux", "Linux"))
    browser = next((name for mark, name in browsers if mark in user_agent), None)
    system = next((name for mark, name in systems if mark in user_agent), None)
    return f"{browser or 'Unknown browser'} on {system or 'unknown system'}" if browser or system else "Unknown device"


# Finding people

def find_user(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def find_username(session: Session, username: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.username) == username.strip().lower()))


def normal_phone(value: str) -> str | None:
    """"98765 43210" and "+91 9876543210" are the same number."""
    digits = re.sub(r"[\s()-]", "", value)
    if re.fullmatch(r"\+\d{8,15}", digits):
        return digits
    return DEFAULT_COUNTRY_CODE + digits if re.fullmatch(r"\d{10}", digits) else None


def candidates(session: Session, identifier: str) -> list[User]:
    """Who an email, username or mobile number could mean. A mobile number isn't unique, because it may be unconfirmed."""
    if "@" in identifier:
        user = find_user(session, identifier)
        return [user] if user else []
    phone = normal_phone(identifier)
    if phone:
        return list(session.scalars(select(User).where(User.phone == phone, User.is_active).order_by(User.phone_verified_at.is_(None), User.id).limit(3)))
    user = find_username(session, identifier)
    return [user] if user else []


def check_login(session: Session, identifier: str, password: str) -> tuple[User | None, list[User]]:
    """Returns the user if the password is right, and everyone the login could have meant."""
    people = candidates(session, identifier)
    if not people:
        # Always check a password, so the reply time doesn't show which accounts exist.
        verify_password(password, None)
    user = next((p for p in people if verify_password(password, p.password_hash) and p.is_active), None)
    return user, people


# Creating accounts

def create_workspace(session: Session, full_name: str) -> Organization:
    """Every signup starts its own company, so a new account never sees anybody else's data."""
    organization = Organization(name=f"{full_name}'s workspace", slug=f"workspace-{secrets.token_hex(8)}")
    session.add(organization)
    session.flush()
    return organization


def discard_unverified(session: Session, user: User | None) -> bool:
    """Removes a signup that was never confirmed, with its empty workspace. True if the name or email is now free."""
    if user is None:
        return True
    if user.email_verified_at is not None:
        return False
    alone = session.scalar(select(func.count()).select_from(User).where(User.organization_id == user.organization_id)) == 1
    organization = session.get(Organization, user.organization_id)
    session.delete(user)
    session.flush()
    if alone and organization is not None:
        session.delete(organization)
        session.flush()
    return True


def username_is_free(session: Session, username: str) -> bool:
    user = find_username(session, username)
    return user is None or (user.email_verified_at is None and user.created_at < now() - UNVERIFIED_LIFETIME)


def new_account(session: Session, *, name: str, email: str, username: str | None = None, phone: str | None = None, password: str | None = None, verified: bool = False) -> User:
    user = User(
        organization_id=create_workspace(session, name).id, full_name=name, email=email.strip().lower(), username=username, phone=phone,
        role=UserRole.ADMIN, terms_accepted_at=now(), email_verified_at=now() if verified else None,
    )
    session.add(user)
    session.flush()
    if password:
        set_password(session, user, password)
    return user


# Passwords

def require_strong_password(user_email: str, username: str | None, password: str) -> None:
    problems = password_problems(password, user_email.split("@")[0], username or "")
    if problems:
        raise HTTPException(400, f"Your password still needs: {', '.join(problems)}.")


def was_used_before(session: Session, user: User, password: str) -> bool:
    earlier = session.scalars(select(PasswordHistory.password_hash).where(PasswordHistory.user_id == user.id).order_by(PasswordHistory.id.desc()).limit(REMEMBERED_PASSWORDS))
    return any(verify_password(password, stored) for stored in {user.password_hash, *earlier} if stored)


def set_password(session: Session, user: User, password: str) -> None:
    """Also signs the user out everywhere, in case someone else knew the old password."""
    user.password_hash = hash_password(password)
    session.add(PasswordHistory(user_id=user.id, password_hash=user.password_hash))
    end_all_sessions(session, user)


# Sessions

def start_session(session: Session, user: User, visitor: Visitor | None = None, *, remember: bool = True, needs_two_factor: bool = False) -> str:
    """Returns the token for the browser's cookie."""
    visitor = visitor or Visitor("Unknown device", None)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at <= now()))
    lifetime = timedelta(minutes=TWO_FACTOR_MINUTES) if needs_two_factor else timedelta(days=settings.session_days) if remember else timedelta(hours=settings.short_session_hours)
    token = new_token()
    session.add(UserSession(
        user_id=user.id, token_hash=hash_token(token), expires_at=now() + lifetime, last_seen_at=now(), remember=remember,
        needs_two_factor=needs_two_factor, device=visitor.device, ip_address=visitor.ip_address,
    ))
    session.flush()
    return token


def find_session(session: Session, token: str) -> UserSession | None:
    row = session.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token), UserSession.expires_at > now()))
    if row is None or (not row.remember and row.last_seen_at < now() - timedelta(minutes=settings.idle_minutes)):
        return None
    return row


def user_for_token(session: Session, token: str, *, needs_two_factor: bool = False) -> User | None:
    row = find_session(session, token)
    if row is None or row.needs_two_factor is not needs_two_factor:
        return None
    if row.last_seen_at < now() - timedelta(minutes=1):
        row.last_seen_at = now()
        session.commit()
    user = session.get(User, row.user_id)
    return user if user and user.is_active else None


def end_session(session: Session, token: str) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))


def end_all_sessions(session: Session, user: User, keep_token: str | None = None) -> None:
    query = delete(UserSession).where(UserSession.user_id == user.id)
    session.execute(query.where(UserSession.token_hash != hash_token(keep_token)) if keep_token else query)
    session.flush()


def record_login(session: Session, user: User, visitor: Visitor, method: str, succeeded: bool) -> str | None:
    """Adds to the login history. Returns a warning when a successful sign-in looks unusual."""
    warning = None
    if succeeded:
        good = select(LoginEvent.id).where(LoginEvent.user_id == user.id, LoginEvent.succeeded).limit(1)
        failures = session.scalar(select(func.count()).select_from(LoginEvent).where(
            LoginEvent.user_id == user.id, LoginEvent.succeeded.is_(False), LoginEvent.created_at > now() - timedelta(hours=1)))
        if failures and failures >= 3:
            warning = "after_wrong_passwords"
        elif session.scalar(good) and not session.scalar(good.where(LoginEvent.device == visitor.device)):
            warning = "new_device"
    session.add(LoginEvent(user_id=user.id, succeeded=succeeded, method=method, device=visitor.device, ip_address=visitor.ip_address, warning=warning, created_at=now()))
    session.flush()
    return warning


# Two-step login

def check_two_factor(session: Session, user: User, code: str) -> bool:
    """Accepts a code from the authenticator app, or a recovery code, once each."""
    code = re.sub(r"[\s-]", "", code).lower()
    session.refresh(user, with_for_update=True)
    if re.fullmatch(r"\d{6}", code) and user.totp_secret:
        step = matching_totp_step(user.totp_secret, code)
        if step is None or (user.totp_last_step is not None and step <= user.totp_last_step):
            return False
        user.totp_last_step = step
        return True
    hashed = hash_token(code)
    if hashed not in user.recovery_codes:
        return False
    user.recovery_codes = [c for c in user.recovery_codes if c != hashed]
    return True


def account(session: Session, user: User) -> dict:
    """What the website needs to know about the signed-in user and their company."""
    organization = session.get_one(Organization, user.organization_id)
    has_data = session.scalar(select(Customer.id).where(Customer.organization_id == organization.id).limit(1)) is not None
    # The newest successful sign-in is this one, so the one before it is the "last login".
    previous = session.scalar(select(LoginEvent).where(LoginEvent.user_id == user.id, LoginEvent.succeeded).order_by(LoginEvent.id.desc()).offset(1).limit(1))
    return {
        "user": {
            "id": user.id, "name": user.full_name, "email": user.email, "role": user.role, "phone": user.phone or "", "username": user.username or "",
            "phone_verified": user.phone_verified_at is not None, "two_factor": user.totp_enabled_at is not None, "has_password": user.password_hash is not None,
        },
        "organization": {
            "id": organization.id, "name": organization.name, "website": organization.website or "",
            "industry": organization.industry or "", "size": organization.company_size or "", "timezone": organization.timezone,
        },
        "has_data": has_data,
        "last_login": {"at": previous.created_at, "device": previous.device} if previous else None,
    }

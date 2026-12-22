"""Signing in and out. The browser holds a random token, and the database holds only its hash."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, hash_token, new_token, verify_password
from app.models import Customer, Organization, User, UserSession


def find_user(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def check_login(session: Session, email: str, password: str) -> User | None:
    user = find_user(session, email)
    # Always check a password, so the reply time doesn't show which emails have an account.
    correct = verify_password(password, user.password_hash if user else None)
    return user if user and correct and user.is_active else None


def start_session(session: Session, user: User) -> str:
    """Returns the token for the browser's cookie."""
    now = datetime.now(timezone.utc)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at <= now))
    token = new_token()
    session.add(UserSession(user_id=user.id, token_hash=hash_token(token), expires_at=now + timedelta(days=settings.session_days)))
    session.flush()
    return token


def user_for_token(session: Session, token: str) -> User | None:
    return session.scalar(
        select(User).join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > datetime.now(timezone.utc), User.is_active)
    )


def end_session(session: Session, token: str) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))


def set_password(session: Session, user: User, password: str) -> None:
    """Also signs the user out everywhere, in case someone else knew the old password."""
    user.password_hash = hash_password(password)
    session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    session.flush()


def account(session: Session, user: User) -> dict:
    """What the website needs to know about the signed-in user and their company."""
    organization = session.get_one(Organization, user.organization_id)
    has_data = session.scalar(select(Customer.id).where(Customer.organization_id == organization.id).limit(1)) is not None
    return {
        "user": {"id": user.id, "name": user.full_name, "email": user.email, "role": user.role, "phone": user.phone or ""},
        "organization": {
            "id": organization.id, "name": organization.name, "website": organization.website or "",
            "industry": organization.industry or "", "size": organization.company_size or "", "timezone": organization.timezone,
        },
        "has_data": has_data,
    }

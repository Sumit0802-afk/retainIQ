"""Six-digit codes: made here, sent by mailer.py, and checked here."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, hash_token, new_code, new_token, verify_password
from app.models import AuthCode, User
from app.models.enums import CodePurpose
from app.services import audit

LIFETIME = timedelta(minutes=10)
RESEND_AFTER = timedelta(seconds=60)
MAX_ATTEMPTS = 5
MAX_PER_HOUR = 6
# After a correct password. Higher, so that strangers asking for codes can't keep the owner out.
MAX_PER_HOUR_WITH_PASSWORD = 20
# Reserved for examples, so nothing sent there can arrive. The demo accounts use them.
NO_INBOX = (".example", ".test", ".invalid", ".localhost", "@example.com", "@example.org", "@example.net")

SUBJECTS = {
    CodePurpose.VERIFY_EMAIL: "Confirm your email for RetainIQ",
    CodePurpose.LOGIN: "Your RetainIQ sign-in code",
    CodePurpose.RESET_PASSWORD: "Reset your RetainIQ password",
}


def now() -> datetime:
    return datetime.now(timezone.utc)


def _recent(session: Session, user: User, purpose: CodePurpose) -> tuple[int, datetime | None]:
    return session.execute(
        select(func.count(), func.max(AuthCode.created_at))
        .where(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.created_at > now() - timedelta(hours=1))
    ).one()


def may_send(session: Session, user: User, purpose: CodePurpose, new_address: bool = False, per_hour: int = MAX_PER_HOUR) -> bool:
    """A corrected address doesn't wait out the pause, but it still counts towards the hourly limit."""
    count, latest = _recent(session, user, purpose)
    return count < per_hour and (new_address or latest is None or now() - latest >= RESEND_AFTER)


def has_fresh_code(session: Session, user: User, purpose: CodePurpose) -> bool:
    """Whether a code sent less than a minute ago can still be used."""
    return session.scalar(
        select(func.count()).where(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.used_at.is_(None), AuthCode.created_at > now() - RESEND_AFTER)
    ) > 0


def withdraw(session: Session, user: User, purpose: CodePurpose) -> None:
    """Forgets a code that couldn't be sent, so the next try doesn't have to wait."""
    session.execute(delete(AuthCode).where(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.used_at.is_(None)))


def can_receive(user: User) -> bool:
    return not user.email.lower().endswith(NO_INBOX)


def create_code(session: Session, user: User, purpose: CodePurpose) -> tuple[str, str]:
    """Returns the code and the link token. Older codes for the same purpose stop working."""
    session.execute(update(AuthCode).where(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.used_at.is_(None)).values(used_at=now()))
    code, token = new_code(), new_token()
    session.add(AuthCode(user_id=user.id, purpose=purpose, code_hash=hash_password(code), token_hash=hash_token(token), expires_at=now() + LIFETIME, created_at=now()))
    session.flush()
    return code, token


def message_for(purpose: CodePurpose, name: str, code: str, token: str) -> tuple[str, str]:
    lines = [f"Hi {name},", "", f"Your code is {code}", "", "It works for 10 minutes."]
    # A link to localhost makes an email look like spam, and opens nothing on a phone.
    if purpose is CodePurpose.RESET_PASSWORD and settings.is_online:
        lines += ["", "Or open this link to choose a new password:", f"{settings.website_url}/reset-password?token={token}"]
    lines += ["", "If you didn't ask for this, you can ignore this email. Never share the code with anyone."]
    return SUBJECTS[purpose], "\n".join(lines)


def check_code(session: Session, user: User | None, purpose: CodePurpose, code: str) -> AuthCode:
    """Uses the code up, or explains what is wrong with it. An unknown user gets the same answer as a wrong code."""
    row = user and session.scalar(
        select(AuthCode).where(AuthCode.user_id == user.id, AuthCode.purpose == purpose, AuthCode.used_at.is_(None))
        .order_by(AuthCode.id.desc()).limit(1).with_for_update()
    )
    if row and row.attempts >= MAX_ATTEMPTS:
        _note(session, user, purpose, "blocked")
        session.commit()
        raise HTTPException(429, "Too many wrong codes. Ask for a new one.")
    if row and row.expires_at <= now():
        raise HTTPException(400, "This code has expired. Ask for a new one.")
    if not verify_password(code, row.code_hash if row else None):
        if row:
            row.attempts += 1
            _note(session, user, purpose, "failed")
            # Saved even though the request fails, or the limit would never be reached.
            session.commit()
        raise HTTPException(400, "That code isn't right. Check it and try again.")
    row.used_at = now()
    _note(session, user, purpose, "verified")
    session.flush()
    return row


def _note(session: Session, user: User, purpose: CodePurpose, outcome: str) -> None:
    """For the audit log. Says which kind of code it was, never the code."""
    audit.record(session, user.organization_id, user, f"otp.{outcome}", "user", user.id, {"purpose": purpose.value})


def find_token(session: Session, purpose: CodePurpose, token: str) -> AuthCode | None:
    return session.scalar(
        select(AuthCode).where(AuthCode.token_hash == hash_token(token), AuthCode.purpose == purpose, AuthCode.used_at.is_(None), AuthCode.expires_at > now())
        .with_for_update()
    )

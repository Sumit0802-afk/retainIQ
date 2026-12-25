from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin, choice
from app.db.encrypted import EncryptedText
from app.models.enums import CodePurpose, UserRole


class Organization(IdMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    website: Mapped[str | None] = mapped_column(String(255))
    industry: Mapped[str | None] = mapped_column(String(80))
    company_size: Mapped[str | None] = mapped_column(String(40))
    timezone: Mapped[str] = mapped_column(String(64), server_default="Asia/Kolkata")


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"
    # Emails and usernames are unique whatever their capitalisation.
    __table_args__ = (
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        Index("uq_users_username_lower", text("lower(username)"), unique=True),
        Index("ix_users_phone", "phone"),
    )

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[UserRole] = mapped_column(choice(UserRole, "role"), server_default=UserRole.MEMBER.value)
    phone: Mapped[str | None] = mapped_column(String(20))
    # Holds a hash only, never a password. Without one, the user can't sign in.
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    username: Mapped[str | None] = mapped_column(String(30))
    # Nobody can sign in until their email is confirmed.
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The authenticator app's secret. Two-step login is on once `totp_enabled_at` is set.
    totp_secret: Mapped[str | None] = mapped_column(EncryptedText(255))
    totp_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The time step of the last accepted code, so one code can't be used twice.
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    # Hashes of the unused recovery codes.
    recovery_codes: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))


class UserSession(IdMixin, Base):
    """One signed-in browser. Deleting the row signs it out."""

    __tablename__ = "user_sessions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # The browser has the token itself. A copy of this table can't be used to sign in.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # The browser gets a new token now and then. The one before it is remembered, so that using a copied one is noticed.
    previous_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    rotated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # When the browser first used the new token. Until then the one before it still works, in case the reply got lost.
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # "Keep me signed in". Without it, the session also ends after a while without activity.
    remember: Mapped[bool] = mapped_column(server_default=text("true"))
    # True between the password and the authenticator code. Such a session opens nothing else.
    needs_two_factor: Mapped[bool] = mapped_column(server_default=text("false"))
    device: Mapped[str] = mapped_column(String(80), server_default="Unknown device")
    ip_address: Mapped[str | None] = mapped_column(String(45))


class AuthCode(IdMixin, Base):
    """A six-digit code, or a link, sent to someone to prove an email or phone is theirs."""

    __tablename__ = "auth_codes"
    __table_args__ = (Index("ix_auth_codes_user_id_purpose_created_at", "user_id", "purpose", "created_at"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[CodePurpose] = mapped_column(choice(CodePurpose, "purpose"))
    code_hash: Mapped[str] = mapped_column(String(255))
    # For the link in a reset email, and for correcting an address during signup.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PasswordHistory(IdMixin, Base):
    """Hashes of earlier passwords, so they can't be used again."""

    __tablename__ = "password_history"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginEvent(IdMixin, Base):
    """Every attempt to sign in to an account that exists."""

    __tablename__ = "login_events"
    __table_args__ = (Index("ix_login_events_user_id_created_at", "user_id", "created_at"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    succeeded: Mapped[bool]
    method: Mapped[str] = mapped_column(String(20))
    device: Mapped[str] = mapped_column(String(80))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    # Why the sign-in stood out: a new device, or several wrong passwords just before it.
    warning: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OAuthAccount(IdMixin, Base):
    """Links a user to their Google or GitHub account."""

    __tablename__ = "oauth_accounts"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(20))
    # The provider's own id for the person. Emails can change, this can't.
    subject: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(IdMixin, Base):
    """Who changed what. Rows are only ever added."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_organization_id_created_at", "organization_id", "created_at"),
        Index("ix_audit_logs_entity_type_entity_id", "entity_type", "entity_id"),
    )

    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[int | None] = mapped_column(BigInteger)
    # Never holds passwords, codes, tokens or keys. See app/services/audit.py.
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    device: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

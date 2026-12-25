from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.core.security import MAX_PASSWORD_LENGTH
from app.schemas.common import CamelModel

Trimmed = StringConstraints(strip_whitespace=True)


Email = Annotated[str, Trimmed, Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
Username = Annotated[str, Trimmed, Field(pattern=r"^[A-Za-z][A-Za-z0-9_.]{2,29}$")]
# With the country code. Indian numbers have exactly 10 digits after it.
Phone = Annotated[str, Trimmed, Field(pattern=r"^(\+91[6-9]\d{9}|\+(9[02-9]|[1-8]\d)\d{6,13})$")]
Password = Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]
Code = Annotated[str, Trimmed, Field(pattern=r"^\d{6}$")]
Token = Annotated[str, Field(min_length=20, max_length=100)]


class AuthOptions(CamelModel):
    """What is set up on this server, so the website only offers what works."""

    google: bool
    github: bool
    sms: bool
    email: Literal["email", "console", "off"]


class SignupInput(CamelModel):
    name: Annotated[str, Trimmed, Field(min_length=2, max_length=60)]
    username: Username
    email: Email
    phone: Phone
    password: Password
    accept_terms: Literal[True]
    accept_privacy: Literal[True]


class CodeSent(CamelModel):
    email: str
    # Lets this browser correct the address before it is confirmed.
    token: str | None = None
    expires_in: int
    resend_in: int


class ContactChange(CamelModel):
    token: Token
    email: Email
    phone: Phone | None = None


class EmailInput(CamelModel):
    email: Email


class EmailCode(CamelModel):
    email: Email
    code: Code


class CodeLogin(EmailCode):
    remember: bool = False


class LoginInput(CamelModel):
    # An email, a username or a mobile number.
    identifier: Annotated[str, Trimmed, Field(min_length=3, max_length=255)]
    password: Password
    remember: bool = False


class TwoFactorInput(CamelModel):
    # From the authenticator app, or a recovery code.
    code: Annotated[str, Trimmed, Field(min_length=6, max_length=20)]


class ResetCheck(CamelModel):
    """Either the link's token, or the email and code."""

    token: Token | None = None
    email: Email | None = None
    code: Code | None = None


class ResetToken(CamelModel):
    token: str


class ResetInput(CamelModel):
    token: Token
    password: Password


class PasswordChange(CamelModel):
    current: str = Field(max_length=MAX_PASSWORD_LENGTH)
    password: Password


class PasswordConfirm(CamelModel):
    password: str = Field(max_length=MAX_PASSWORD_LENGTH)


class SessionOut(CamelModel):
    id: int
    device: str
    ip_address: str | None
    created_at: datetime
    last_seen_at: datetime
    current: bool


class LoginEventOut(CamelModel):
    id: int
    succeeded: bool
    method: str
    device: str
    ip_address: str | None
    warning: str | None
    created_at: datetime


class AuditEntry(CamelModel):
    id: int
    at: datetime
    action: str
    # Empty when the person's account no longer exists.
    person: str | None
    entity_type: str
    entity_id: int | None
    details: dict
    ip_address: str | None
    device: str | None


class AuditPage(CamelModel):
    rows: list[AuditEntry]
    total: int


class TwoFactorSetup(CamelModel):
    secret: str
    uri: str


class RecoveryCodes(CamelModel):
    codes: list[str]


class LastLogin(CamelModel):
    at: datetime
    device: str


class AccountUser(CamelModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "member", "viewer"]
    phone: str
    username: str
    phone_verified: bool
    two_factor: bool
    has_password: bool


class AccountOrganization(CamelModel):
    id: int
    name: str
    website: str
    industry: str
    size: str
    timezone: str


class Account(CamelModel):
    user: AccountUser
    organization: AccountOrganization
    # False until the company has at least one customer.
    has_data: bool
    last_login: LastLogin | None


class LoginResult(CamelModel):
    """`account` is set only when the person is signed in. The other steps come first."""

    step: Literal["done", "two_factor", "verify_email", "email_code"]
    account: Account | None = None
    verify: CodeSent | None = None


class ProfileUpdate(CamelModel):
    name: Annotated[str, Trimmed, Field(min_length=2, max_length=60)]
    phone: Annotated[str, Trimmed, Field(pattern=r"^$|^\+?[\d\s-]{8,16}$")]


class OrganizationUpdate(CamelModel):
    name: Annotated[str, Trimmed, Field(min_length=2, max_length=80)]
    website: Annotated[str, Trimmed, Field(max_length=255, pattern=r"^$|^https?://\S+$")]
    industry: str = Field(max_length=80)
    size: str = Field(max_length=40)
    timezone: str = Field(min_length=1, max_length=64)

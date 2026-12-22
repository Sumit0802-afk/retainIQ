from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.core.security import MAX_PASSWORD_LENGTH
from app.schemas.common import CamelModel

Trimmed = StringConstraints(strip_whitespace=True)


class LoginInput(CamelModel):
    email: Annotated[str, Trimmed, Field(min_length=3, max_length=255)]
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class AccountUser(CamelModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "member", "viewer"]
    phone: str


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


class ProfileUpdate(CamelModel):
    name: Annotated[str, Trimmed, Field(min_length=2, max_length=60)]
    phone: Annotated[str, Trimmed, Field(pattern=r"^$|^\+?[\d\s-]{8,16}$")]


class OrganizationUpdate(CamelModel):
    name: Annotated[str, Trimmed, Field(min_length=2, max_length=80)]
    website: Annotated[str, Trimmed, Field(max_length=255, pattern=r"^$|^https?://\S+$")]
    industry: str = Field(max_length=80)
    size: str = Field(max_length=40)
    timezone: str = Field(min_length=1, max_length=64)

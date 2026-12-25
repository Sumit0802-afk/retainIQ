"""Creates a login, or sets a new password for one that already exists.

    python -m scripts.create_user demo@retainiq.example --name "Demo User"
    python -m scripts.create_user owner@acme.example --name "Asha Rao" --company "Acme"

Without --company, the user joins the demo workspace. A company name that doesn't exist yet is created, and its first
user becomes the admin. The password is asked for and never shown, so it can't end up in your command history.
"""

import argparse
import re
import sys
from getpass import getpass

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from app.db.session import engine
from app.models import Organization, User
from app.models.enums import UserRole
from app.services.audit import record
from app.services.auth import find_user, now, set_password


def find_or_create_company(session: Session, name: str | None) -> tuple[Organization, bool]:
    if name is None:
        organization = session.scalar(select(Organization).where(Organization.slug == settings.organization_slug))
        if organization is None:
            raise SystemExit("The demo workspace doesn't exist yet. Run: python -m scripts.seed")
        return organization, False
    name = name.strip()
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80]
    if not slug:
        raise SystemExit("Give the company a name with English letters or numbers.")
    organization = session.scalar(select(Organization).where((func.lower(Organization.name) == name.lower()) | (Organization.slug == slug)))
    if organization is not None:
        return organization, False
    organization = Organization(name=name, slug=slug)
    session.add(organization)
    session.flush()
    return organization, True


def create_user(session: Session, email: str, password: str, name: str | None, company: str | None) -> str:
    """Returns a sentence that says what was done."""
    email = email.strip().lower()
    user = find_user(session, email)
    if user is not None:
        organization = session.get_one(Organization, user.organization_id)
        if company is not None and find_or_create_company(session, company)[0].id != organization.id:
            raise SystemExit(f"{email} already belongs to {organization.name}. Use another email for {company}.")
        set_password(session, user, password)
        user.email_verified_at = user.email_verified_at or now()
        record(session, organization.id, user, "password.set_by_script", "user", user.id)
        return f"New password saved for {email} ({organization.name})."
    organization, is_new = find_or_create_company(session, company)
    first = session.scalar(select(User.id).where(User.organization_id == organization.id).limit(1)) is None
    user = User(organization_id=organization.id, email=email, full_name=(name or email.split("@")[0]).strip(), role=UserRole.ADMIN if first else UserRole.MEMBER, email_verified_at=now())
    session.add(user)
    session.flush()
    set_password(session, user, password)
    record(session, organization.id, user, "account.created_by_script", "user", user.id, {"role": user.role.value})
    return f"{'New company and user' if is_new else 'User'} created: {email}, {organization.name}, {user.role.value}."


def ask_password() -> str:
    password = getpass("Choose a password (nothing appears while you type): ")
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        sys.exit(f"Use {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters. Nothing was saved.")
    if getpass("Type it again: ") != password:
        sys.exit("The two passwords don't match. Nothing was saved.")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--name", help="the person's full name")
    parser.add_argument("--company", help="leave out for the demo workspace")
    args = parser.parse_args()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", args.email.strip()):
        parser.error("enter a full email address, like name@company.com")
    password = ask_password()
    try:
        with Session(engine) as session, session.begin():
            print(create_user(session, args.email, password, args.name, args.company))
    except OperationalError as error:
        sys.exit(f"Can't connect to PostgreSQL. Start Docker and check DATABASE_URL in .env.\n{error.orig}")
    except ProgrammingError as error:
        sys.exit(f"The tables are missing or out of date. Run: alembic upgrade head\n{error.orig}")


if __name__ == "__main__":
    main()

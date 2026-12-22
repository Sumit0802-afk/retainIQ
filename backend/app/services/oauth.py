"""Signing in with Google or GitHub. Each needs a client id and secret in .env."""

import base64
import hashlib
import logging
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import OAuthAccount, User
from app.services import auth

logger = logging.getLogger("uvicorn.error")


class OAuthError(Exception):
    """The text is one of the codes in the website's login page."""


@dataclass(frozen=True)
class Provider:
    authorize_url: str
    token_url: str
    scope: str


PROVIDERS = {
    "google": Provider("https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "openid email profile"),
    "github": Provider("https://github.com/login/oauth/authorize", "https://github.com/login/oauth/access_token", "read:user user:email"),
}


@dataclass
class Person:
    subject: str
    email: str
    name: str


def credentials(provider: str) -> tuple[str, str] | None:
    client_id, secret = {
        "google": (settings.google_client_id, settings.google_client_secret), "github": (settings.github_client_id, settings.github_client_secret),
    }[provider]
    return (client_id, secret.get_secret_value()) if client_id and secret.get_secret_value() else None


def callback_url(provider: str) -> str:
    return f"{settings.api_url}/api/v1/auth/oauth/{provider}/callback"


def authorize_url(provider: str, client_id: str, state: str, verifier: str) -> str:
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return f"{PROVIDERS[provider].authorize_url}?" + urlencode({
        "client_id": client_id, "redirect_uri": callback_url(provider), "response_type": "code", "scope": PROVIDERS[provider].scope,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
    })


def fetch_person(provider: str, code: str, verifier: str) -> Person:
    """Swaps the provider's code for the person's id and confirmed email."""
    client_id, secret = credentials(provider) or ("", "")
    try:
        with httpx.Client(timeout=15, headers={"Accept": "application/json"}) as http:
            answer = http.post(PROVIDERS[provider].token_url, data={
                "client_id": client_id, "client_secret": secret, "code": code, "redirect_uri": callback_url(provider),
                "grant_type": "authorization_code", "code_verifier": verifier,
            }).raise_for_status().json()
            if "access_token" not in answer:
                raise OAuthError("failed")
            http.headers["Authorization"] = f"Bearer {answer['access_token']}"
            if provider == "google":
                person = http.get("https://openidconnect.googleapis.com/v1/userinfo").raise_for_status().json()
                if person.get("email_verified") is not True:
                    raise OAuthError("no_email")
                return Person(str(person["sub"]), person["email"], person.get("name") or person["email"].split("@")[0])
            person = http.get("https://api.github.com/user").raise_for_status().json()
            emails = http.get("https://api.github.com/user/emails").raise_for_status().json()
            email = next((e["email"] for e in emails if e.get("primary") and e.get("verified")), None)
            if email is None:
                raise OAuthError("no_email")
            return Person(str(person["id"]), email, person.get("name") or person["login"])
    except (httpx.HTTPError, KeyError, ValueError) as error:
        logger.error("Sign-in with %s failed: %s", provider, error)
        raise OAuthError("failed") from error


def user_for_person(session: Session, provider: str, person: Person) -> User:
    """Finds the linked user, or links one with the same email, or creates an account."""
    linked = session.scalar(select(User).join(OAuthAccount, OAuthAccount.user_id == User.id).where(OAuthAccount.provider == provider, OAuthAccount.subject == person.subject))
    if linked is not None:
        return linked
    user = auth.find_user(session, person.email)
    if user is not None and user.email_verified_at is None:
        # Someone signed up with this email but never proved it was theirs. Their password must not open this account.
        auth.discard_unverified(session, user)
        user = None
    if user is None:
        user = auth.new_account(session, name=person.name[:60], email=person.email, verified=True)
    session.add(OAuthAccount(user_id=user.id, provider=provider, subject=person.subject))
    session.flush()
    return user

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# In the example settings for your own computer, so everybody knows it.
PUBLIC_PASSWORD = "local_dev_password"
# Always this file, whichever folder the API is started from.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    app_name: str = "RetainIQ"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://retainiq:local_dev_password@127.0.0.1:15432/retainiq"
    # Comma-separated list of websites allowed to call the API.
    cors_origins: str = "http://localhost:3000"
    # The demo workspace, used by the scripts. Website requests use the signed-in user's company instead.
    organization_slug: str = "demo-workspace"
    # How long computed figures are reused before the database is read again.
    cache_seconds: int = 300
    # How long someone stays signed in.
    session_days: int = 7
    # Without "Keep me signed in": the longest session, and how long it may sit unused.
    short_session_hours: int = 12
    idle_minutes: int = 60

    # How often a signed-in browser gets a new token. The old one stops working soon after.
    session_rotate_minutes: int = 30

    # Encrypts the authenticator app secrets in the database. Any random text of 32 or more characters.
    # Once set, it must stay the same, or those people can't finish signing in.
    data_encryption_key: SecretStr = SecretStr("")

    # Where the website is, for the links in emails.
    website_url: str = "http://localhost:3000"
    # Where this API is, for Google and GitHub to send people back to. Online, the website passes requests on to the API,
    # so it is the website's address unless set.
    api_url: str = "http://localhost:8000"
    # True when a hosting service passes requests on. The visitor's address then comes from X-Forwarded-For.
    behind_proxy: bool = False

    # Email for codes and alerts. While it is empty, codes appear in the API's window, except in production.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    mail_from: str = ""
    # Sends through Brevo's web address instead of SMTP. For hosts that block email ports, such as Render's free plan.
    brevo_api_key: SecretStr = SecretStr("")

    # Asks for an emailed code after a correct password. Accounts with an authenticator app use that instead.
    login_email_code: bool = True

    # Text messages through Twilio. Optional.
    twilio_account_sid: str = ""
    twilio_auth_token: SecretStr = SecretStr("")
    twilio_from: str = ""

    # "Continue with" buttons. Each one appears once both of its values are set.
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    github_client_id: str = ""
    github_client_secret: SecretStr = SecretStr("")

    # The assistant uses Gemini when a key is set, and keyword matching otherwise.
    # Flash-Lite comes first because it answers fastest, and the tools do the hard part.
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # Tried in this order when the first model is busy, too slow or at its usage limit. Comma-separated.
    gemini_fallback_models: str = "gemini-3.6-flash,gemini-3.8-flash"

    # utf-8-sig, because Notepad can save an invisible mark at the start that would hide the first setting.
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8-sig", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, value: str) -> str:
        """Database hosts give an address that starts with postgresql:// or postgres://, without naming the driver."""
        value = value.strip().strip("'\"")
        scheme, separator, rest = value.partition("://")
        return f"postgresql+psycopg://{rest}" if separator and scheme in ("postgresql", "postgres") else value

    @field_validator("website_url", "api_url")
    @classmethod
    def no_slash_at_the_end(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @model_validator(mode="after")
    def find_api_online(self):
        if self.app_env == "production" and "api_url" not in self.model_fields_set:
            self.api_url = self.website_url
        return self

    @model_validator(mode="after")
    def encrypt_database_traffic(self):
        """Online, a database on another host must be reached over TLS. A name without a dot is a container on the same server."""
        address = urlsplit(self.database_url)
        if self.app_env == "production" and "." in (address.hostname or "") and address.hostname != "127.0.0.1" and "sslmode" not in parse_qs(address.query):
            self.database_url += ("&" if address.query else "?") + "sslmode=require"
        return self

    @field_validator("data_encryption_key")
    @classmethod
    def long_enough(cls, value: SecretStr) -> SecretStr:
        if 0 < len(value.get_secret_value()) < 32:
            raise ValueError("DATA_ENCRYPTION_KEY needs at least 32 characters")
        return value

    def refuse_unsafe_start(self) -> None:
        """Stops an online server that still uses the password from this public repository."""
        if self.app_env == "production" and PUBLIC_PASSWORD in self.database_url:
            raise RuntimeError("DATABASE_URL still has the example password. Set your own database address before going online.")

    def warnings(self) -> list[str]:
        """What makes an online server less safe than it could be. Never holds a value."""
        if self.app_env != "production":
            return []
        found = []
        if not self.website_url.startswith("https://"):
            found.append("WEBSITE_URL doesn't start with https://. Signing in needs HTTPS.")
        if not self.data_encryption_key.get_secret_value():
            found.append("DATA_ENCRYPTION_KEY is not set, so authenticator app secrets are stored unencrypted.")
        return found

    @property
    def is_online(self) -> bool:
        """False while the website only opens on this computer."""
        return urlsplit(self.website_url).hostname not in ("localhost", "127.0.0.1", "::1")

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]
        if self.app_env == "production":
            # Only secure websites may use an online API, and never one that runs on a visitor's own computer.
            origins = [origin for origin in origins if origin.startswith("https://") and urlsplit(origin).hostname != "localhost"]
        return origins if self.website_url in origins else [*origins, self.website_url]


def _saved_at() -> float | None:
    return ENV_FILE.stat().st_mtime if ENV_FILE.exists() else None


settings = Settings()
_loaded = _saved_at()


def refresh_settings() -> None:
    """Picks up changes to .env in a running API, so new email keys work without a restart."""
    global _loaded
    saved = _saved_at()
    if saved == _loaded:
        return
    _loaded = saved
    fresh = Settings()
    for name in Settings.model_fields:
        setattr(settings, name, getattr(fresh, name))

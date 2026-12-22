from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    # The assistant uses Gemini when a key is set, and keyword matching otherwise.
    # Flash-Lite comes first because it answers fastest, and the tools do the hard part.
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # Tried in this order when the first model is busy, too slow or at its usage limit. Comma-separated.
    gemini_fallback_models: str = "gemini-3.6-flash,gemini-3.8-flash"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "RetainIQ"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://retainiq:local_dev_password@127.0.0.1:15432/retainiq"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

"""Database tests run in their own `retainiq_test` database, never in yours."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import settings

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def no_gemini_key(monkeypatch):
    """Tests never use the key in your .env, so they cost nothing and need no internet."""
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(""))


@pytest.fixture(scope="session")
def alembic_config():
    server = make_url(os.environ.get("TEST_DATABASE_URL", settings.database_url))
    test_url = server.set(database="retainiq_test").render_as_string(hide_password=False)
    admin = create_engine(server.set(database="postgres"), isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
    try:
        with admin.connect() as connection:
            connection.execute(text("DROP DATABASE IF EXISTS retainiq_test WITH (FORCE)"))
            connection.execute(text("CREATE DATABASE retainiq_test"))
    except OperationalError:
        pytest.skip("PostgreSQL isn't running. Start it with: docker compose -f infra/docker-compose.yml up -d")
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["database_url"] = test_url
    command.upgrade(config, "head")
    yield config
    with admin.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS retainiq_test WITH (FORCE)"))
    admin.dispose()


@pytest.fixture
def db(alembic_config):
    """A session whose changes are undone after each test."""
    engine = create_engine(alembic_config.attributes["database_url"])
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
    engine.dispose()

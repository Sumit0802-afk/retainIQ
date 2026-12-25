from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db import tenancy  # noqa: F401  Keeps signed-in requests inside their company.

# Connections open on first use, so importing this module never needs a running database.
# Neon's "-pooler" address shares connections between requests, so statements must not be prepared on one of them.
connect_args = {"prepare_threshold": None} if "-pooler." in settings.database_url else {}
# An error message must not carry customers' details into the log.
engine = create_engine(settings.database_url, pool_pre_ping=True, hide_parameters=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with SessionLocal() as session:
        yield session

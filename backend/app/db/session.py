from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# Connections open on first use, so importing this module never needs a running database.
# Neon's "-pooler" address shares connections between requests, so statements must not be prepared on one of them.
connect_args = {"prepare_threshold": None} if "-pooler." in settings.database_url else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with SessionLocal() as session:
        yield session

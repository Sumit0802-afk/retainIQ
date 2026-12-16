from alembic import context
from sqlalchemy import create_engine, pool

import app.models  # noqa: F401  Registers every table.
from app.core.config import settings
from app.db.base import Base

target_metadata = Base.metadata
# Tests pass their own address. Everything else uses DATABASE_URL.
url = context.config.attributes.get("database_url", settings.database_url)


def run_offline() -> None:
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()

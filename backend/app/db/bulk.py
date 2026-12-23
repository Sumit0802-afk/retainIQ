"""Fast ways to write many rows. Used by the seed script and by CSV imports."""

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session


def copy(session: Session, table: str, columns: str, rows: Iterable[tuple]) -> None:
    """PostgreSQL COPY, which is far faster than INSERT for large batches."""
    with session.connection().connection.cursor() as cursor:
        with cursor.copy(f"COPY {table} ({columns}) FROM STDIN") as stream:
            for row in rows:
                stream.write_row(row)


def reserve_ids(session: Session, table: str, count: int) -> list[int]:
    query = text("SELECT nextval(pg_get_serial_sequence(:t, 'id')) FROM generate_series(1, :n)")
    return list(session.scalars(query, {"t": table, "n": count}))

"""Fast ways to write many rows. Used by the seed script and by CSV imports."""

from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session


def copy(session: Session, table: str, columns: str, rows: Iterable[tuple]) -> None:
    """PostgreSQL COPY, which is far faster than INSERT for large batches. The table and columns are always our own text."""
    with session.connection().connection.cursor() as cursor:
        cursor.execute("SELECT row_security_active(%s)", (table,))
        # COPY can't check whose rows it writes. A signed-in request copies to a temporary table first, and moves the rows with a normal, checked INSERT.
        checked = cursor.fetchone()[0]
        target = "pending_rows" if checked else table
        if checked:
            cursor.execute(f"CREATE TEMP TABLE {target} ON COMMIT DROP AS SELECT {columns} FROM {table} WITH NO DATA")  # nosec B608
        with cursor.copy(f"COPY {target} ({columns}) FROM STDIN") as stream:
            for row in rows:
                stream.write_row(row)
        if checked:
            cursor.execute(f"INSERT INTO {table} ({columns}) SELECT {columns} FROM {target}")  # nosec B608
            cursor.execute(f"DROP TABLE {target}")


def reserve_ids(session: Session, table: str, count: int) -> list[int]:
    query = text("SELECT nextval(pg_get_serial_sequence(:t, 'id')) FROM generate_series(1, :n)")
    return list(session.scalars(query, {"t": table, "n": count}))

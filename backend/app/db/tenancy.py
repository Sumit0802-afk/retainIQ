"""Keeps each request inside its own company, in the database itself.

Every query already asks for one company's rows. This is the second wall: once someone is signed in, their request
works as the database role `retainiq_app`, which PostgreSQL shows only the rows of `app.organization_id`. A query that
forgets its company then finds nothing, instead of everybody's data. Migration 0007 has the rules.

Signing in, migrations and scripts need more than one company, so they work as the database's owner.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

APP_ROLE = "retainiq_app"
COMPANY = "company"
# `true` means until the end of the transaction, so nothing is left behind on a shared connection.
# Compiling a query first (jit) costs more than it saves on these.
SCOPE = text("SELECT set_config('app.organization_id', :company, true), set_config('role', :role, true), set_config('jit', 'off', true)")
OWNER = {"company": "", "role": "none"}


@event.listens_for(Session, "after_begin")
def _enter_company(session: Session, _, connection) -> None:
    company = session.info.get(COMPANY)
    if company is not None:
        connection.execute(SCOPE, {"company": str(company), "role": APP_ROLE})


def enter_company(session: Session, organization_id: int) -> None:
    session.info[COMPANY] = organization_id
    if session.in_transaction():
        session.connection().execute(SCOPE, {"company": str(organization_id), "role": APP_ROLE})


def leave_company(session: Session) -> None:
    if session.info.pop(COMPANY, None) is None or not session.in_transaction():
        return
    try:
        session.connection().execute(SCOPE, OWNER)
    except SQLAlchemyError:
        # The transaction had failed already. Undoing it undoes the role too.
        session.rollback()


@contextmanager
def company(session: Session, organization_id: int) -> Iterator[Session]:
    enter_company(session, organization_id)
    try:
        yield session
    finally:
        leave_company(session)

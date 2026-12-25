"""The audit log: who did what, from where. Kept in the database, and written to the server's log as well.

Passwords, codes, tokens and keys never belong here. `_safe` removes them even if someone passes one by mistake.
"""

import logging
import re
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.models import AuditLog, User

if TYPE_CHECKING:
    from app.services.auth import Visitor

logger = logging.getLogger("uvicorn.error")

VISITOR = "visitor"
_SECRET = re.compile(r"password|passcode|token|secret|otp|api_?key|^code$|_code$|recovery|cookie|authorization", re.IGNORECASE)


def _safe(value, name: str = ""):
    if _SECRET.search(name):
        return "[hidden]"
    if isinstance(value, dict):
        return {key: _safe(item, str(key)) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_safe(item) for item in value]
    return value


def record(
    session: Session, organization_id: int, user: User | None, action: str, entity_type: str, entity_id: int | None = None,
    changes: dict | None = None, visitor: "Visitor | None" = None,
) -> None:
    """Adds an entry. It is saved together with the change it describes, when the caller commits."""
    visitor = visitor or session.info.get(VISITOR)
    session.add(AuditLog(
        organization_id=organization_id, user_id=user.id if user else None, action=action, entity_type=entity_type, entity_id=entity_id, changes=_safe(changes or {}),
        ip_address=visitor.ip_address if visitor else None, device=visitor.device if visitor else None,
    ))
    notice(action, visitor, user_id=user.id if user else None, company_id=organization_id)


def notice(action: str, visitor: "Visitor | None" = None, **details) -> None:
    """For the server's log only, such as attempts on accounts that don't exist. Holds ids, never names or emails."""
    where = f" address={visitor.ip_address}" if visitor and visitor.ip_address else ""
    logger.info("security: %s%s%s", action, where, "".join(f" {key}={value}" for key, value in _safe(details).items() if value is not None))

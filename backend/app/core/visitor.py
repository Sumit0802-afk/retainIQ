from collections.abc import Mapping
from ipaddress import ip_address

from app.core.config import settings


def visitor_address(headers: Mapping[str, str], connected: str | None) -> str | None:
    """The visitor's address. Behind a hosting service, it is the first one in X-Forwarded-For.

    Without that, everyone would share the host's address and its limits. Anything that isn't an address is ignored,
    because this text ends up in logs and in the database.
    """
    if settings.behind_proxy:
        try:
            return str(ip_address(headers.get("x-forwarded-for", "").split(",")[0].strip()))
        except ValueError:
            pass
    return connected

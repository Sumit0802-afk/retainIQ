"""The first thing every request meets: limits on how many and how large, before any of it is read or parsed."""

import json

from starlette.datastructures import Headers, MutableHeaders

from app.core.config import settings
from app.core.security import api_limiter, upload_limiter
from app.core.visitor import visitor_address

MAX_BODY = 1024 * 1024
# A 25 MB file, plus the form around it.
MAX_UPLOAD = 26 * 1024 * 1024
DOCS = ("/docs", "/redoc")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-site",
    # Replies belong to one signed-in user, so no browser or hosting service may keep a copy.
    "Cache-Control": "no-store",
}
# The API sends data, never pages. If a browser is tricked into opening a reply as one, nothing in it runs.
POLICY = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers, path = Headers(scope=scope), scope["path"]
        is_upload = scope["method"] == "POST" and path.startswith("/api/v1/imports/")
        started = too_large = False

        async def send_safely(message):
            nonlocal started
            if too_large and not started:
                # Whatever the app made of a request that was cut off doesn't matter.
                return
            if message["type"] == "http.response.start":
                started = True
                reply = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    reply.setdefault(name, value)
                if not path.startswith(DOCS):
                    reply.setdefault("Content-Security-Policy", POLICY)
                if settings.app_env == "production":
                    reply.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
            await send(message)

        async def refuse(status: int, detail: str, **extra: str):
            body = json.dumps({"detail": detail}).encode()
            names = {"content-type": "application/json", "content-length": str(len(body)), "connection": "close", **{k.replace("_", "-"): v for k, v in extra.items()}}
            await send_safely({"type": "http.response.start", "status": status, "headers": [(k.encode(), v.encode()) for k, v in names.items()]})
            await send({"type": "http.response.body", "body": body})

        key = (visitor_address(headers, scope["client"][0] if scope.get("client") else None) or "",)
        for limiter in (api_limiter, upload_limiter) if is_upload else (api_limiter,):
            if not limiter.allow(key):
                return await refuse(429, "Too many requests. Wait a little, then try again.", retry_after=str(limiter.retry_after(key)))

        limit = MAX_UPLOAD if is_upload else MAX_BODY
        message = f"This is too large. The limit is {'25' if is_upload else '1'} MB."
        length = headers.get("content-length", "0")
        if not length.isdigit() or int(length) > limit:
            # Reads a file that is a little too large to its end, because a browser shows the message only after it has sent the file.
            if length.isdigit() and int(length) <= limit * 2:
                more = True
                while more:
                    more = (await receive()).get("more_body", False)
            return await refuse(413, message)

        received = 0

        async def receive_some():
            """Counts what really arrives, because a request can leave out its length."""
            nonlocal received, too_large
            part = await receive()
            received += len(part.get("body", b""))
            if received > limit:
                too_large = True
                return {"type": "http.disconnect"}
            return part

        try:
            await self.app(scope, receive_some, send_safely)
        except Exception:
            if not too_large:
                raise
        if too_large and not started:
            too_large = False
            await refuse(413, message)

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg.errors import UndefinedColumn, UndefinedTable
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.v1 import router
from app.core.config import settings
from app.core.guard import Guard
from app.db.session import SessionLocal
from app.models import Organization
from app.services.snapshot import refresh_in_background


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Starts working out the demo workspace's figures straight away, so its first page loads quickly."""
    settings.refuse_unsafe_start()
    for warning in settings.warnings():
        logging.getLogger("uvicorn.error").warning("security: %s", warning)
    try:
        with SessionLocal() as session:
            organization_id = session.scalar(select(Organization.id).where(Organization.slug == settings.organization_slug))
        if organization_id is not None:
            refresh_in_background(organization_id)
    except SQLAlchemyError as error:
        logging.getLogger("uvicorn.error").warning("Can't reach PostgreSQL yet: %s", error.__class__.__name__)
    yield

app = FastAPI(
    title="RetainIQ API",
    description="Customer Intelligence and Retention Platform.",
    version="0.2.0",
    lifespan=lifespan,
    # The list of every endpoint helps developers, and attackers. Online it is turned off.
    **({"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.app_env == "production" else {}),
)

app.include_router(router)


@app.middleware("http")
async def refuse_other_websites(request: Request, call_next):
    """A second guard against forged requests, besides the SameSite cookie: a change must come from our own website."""
    origin = request.headers.get("origin")
    if origin and request.method not in ("GET", "HEAD", "OPTIONS"):
        own = f"{request.url.scheme}://{request.url.netloc}"
        if origin not in (*settings.cors_origin_list, own):
            return JSONResponse(status_code=403, content={"detail": "This website may not use the API."})
    # Browsers add this one by themselves, also when they leave out the origin.
    if not origin and request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse(status_code=403, content={"detail": "This website may not use the API."})
    return await call_next(request)


@app.middleware("http")
async def explain_crashes(request: Request, call_next):
    """Without this, a crash skips the CORS headers and the browser reports that the server can't be reached."""
    try:
        return await call_next(request)
    except Exception as error:
        logging.getLogger("uvicorn.error").exception("%s %s failed", request.method, request.url.path)
        if isinstance(getattr(error, "orig", None), (UndefinedColumn, UndefinedTable)):
            return JSONResponse(status_code=503, content={"detail": "The database needs an update. Close the RetainIQ windows, then start RetainIQ again."})
        where = "" if settings.app_env == "production" else " The RetainIQ API window shows why."
        return JSONResponse(status_code=500, content={"detail": f"Something went wrong on the server.{where}"})


app.add_middleware(Guard)
# Added last, so that every reply above gets its headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Lets the website send its login cookie. Only the listed websites may do so.
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def explain_wrong_input(_: Request, error: RequestValidationError):
    """Says what is wrong, without repeating what was sent. That could be a password."""
    return JSONResponse(status_code=422, content={"detail": [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in error.errors()]})


@app.exception_handler(OperationalError)
async def database_unreachable(_: Request, error: OperationalError):
    """A clear message instead of a bare 500 when PostgreSQL is stopped."""
    logging.getLogger("uvicorn.error").warning("Can't reach PostgreSQL: %s", error.orig)
    what_to_do = "Try again in a minute." if settings.app_env == "production" else "Start Docker Desktop, then try again."
    return JSONResponse(status_code=503, content={"detail": f"The database can't be reached. {what_to_do}"})

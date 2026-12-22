import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.api.v1 import router
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Organization
from app.services.snapshot import refresh_in_background


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Starts working out the demo workspace's figures straight away, so its first page loads quickly."""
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
    description="Customer Intelligence and Retention Platform. All customer data is synthetic.",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # Lets the website send its login cookie. Only the listed websites may do so.
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)

app.include_router(router)


@app.exception_handler(OperationalError)
async def database_unreachable(_: Request, error: OperationalError):
    """A clear message instead of a bare 500 when PostgreSQL is stopped."""
    logging.getLogger("uvicorn.error").warning("Can't reach PostgreSQL: %s", error.orig)
    return JSONResponse(status_code=503, content={"detail": "The database can't be reached. Start Docker Desktop, then try again."})

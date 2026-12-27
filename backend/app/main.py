import logging
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.body_limit import BodyLimitMiddleware
from app.config import get_settings
from app.db import init_db
from app.limits import client_ip
from app.routers import imports, jobs, layout, profile, session
from app.services.gemini import GeminiError, gemini_error_handler

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the server starts.
    init_db()
    yield


app = FastAPI(
    title="Jobviously API",
    description="Analyze how your resume matches a job description, "
    "then tailor it without inventing anything.",
    version="0.1.0",
    lifespan=lifespan,
)

# Middleware added later wraps the ones added earlier. The size limit goes first so CORS wraps it: a refusal for
# a too-large upload then still carries the CORS headers, and a page on another address can read its message.
app.add_middleware(
    BodyLimitMiddleware,
    max_bytes=settings.max_request_bytes,
    larger={"/api/session/restore": settings.max_backup_bytes},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Headers the page reads from a PDF download (the browser hides other headers from scripts).
    expose_headers=["X-Page-Count", "X-Fit-Changes", "X-Overflow-Lines", "Content-Disposition"],
)

app.add_exception_handler(GeminiError, gemini_error_handler)


@app.exception_handler(sqlite3.OperationalError)
def database_error_handler(_: Request, error: sqlite3.OperationalError) -> JSONResponse:
    """The database is on another server, so it can be out of reach for a moment."""
    logger.error("Database error: %s", error)
    return JSONResponse({"detail": "Saved data is not available right now. Please try again in a minute."}, 503)


app.include_router(profile.router)
app.include_router(imports.router)
app.include_router(jobs.router)
app.include_router(layout.router)
app.include_router(session.router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Used to check that the API is up (also handy for hosting platforms)."""
    return {"status": "ok", "app": "Jobviously"}


@app.get("/api/client-address", tags=["system"])
def client_address(request: Request) -> dict[str, str | int]:
    """Which address the rate limits count this request under, and how it was worked out.

    Used once after deploying, to check TRUSTED_PROXY_HOPS: the address returned must be your own, even when you
    send a made-up X-Forwarded-For header. It only ever shows the caller's own address.
    """
    return {
        "address": client_ip(request),
        "connection": request.client.host if request.client else "unknown",
        "forwarded_for": request.headers.get("x-forwarded-for", ""),
        "trusted_proxy_hops": settings.trusted_proxy_hops,
    }
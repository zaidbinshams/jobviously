from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.body_limit import BodyLimitMiddleware
from app.config import get_settings
from app.db import init_db
from app.routers import imports, jobs, layout, profile, session
from app.services.gemini import GeminiError, gemini_error_handler

settings = get_settings()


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

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Headers the page reads from a PDF download (the browser hides other headers from scripts).
    expose_headers=["X-Page-Count", "X-Fit-Changes", "X-Overflow-Lines", "Content-Disposition"],
)

app.add_middleware(
    BodyLimitMiddleware,
    max_bytes=settings.max_request_bytes,
    larger={"/api/session/restore": settings.max_backup_bytes},
)

app.add_exception_handler(GeminiError, gemini_error_handler)

app.include_router(profile.router)
app.include_router(imports.router)
app.include_router(jobs.router)
app.include_router(layout.router)
app.include_router(session.router)


@app.get("/api/health", tags=["system"])
def health() -> dict[str, str]:
    """Used to check that the API is up (also handy for hosting platforms)."""
    return {"status": "ok", "app": "Jobviously"}
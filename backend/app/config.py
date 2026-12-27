from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> parents[2] is the repo root, where .env lives
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """App settings, loaded from environment variables or the .env file."""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"
    # Comma-separated models to try, in order, if the main model keeps failing.
    gemini_fallback_models: str = ""
    database_url: str = "sqlite:///./data/app.db"
    # When set, everything is saved in this Turso database instead of the local SQLite file.
    turso_database_url: str = ""
    # SecretStr prints as "**********", so the token can't leak into logs.
    turso_auth_token: SecretStr = SecretStr("")
    allowed_origins: str = "http://localhost:5173"

    # --- Limits that keep a free public demo from being drained (see app/limits.py) ---
    # How many AI-using requests (reading a resume, tailoring, converting a layout) one visitor may make per hour.
    rate_ai_per_hour: int = 30
    # How many PDF or LaTeX builds one visitor may ask for per hour.
    rate_build_per_hour: int = 60
    # How many AI-using requests everyone together may make per day. Set it below your Gemini key's daily quota.
    ai_daily_limit: int = 150
    # How many heavy jobs (OCR, LaTeX builds) may run at the same moment. Keeps memory low on a small server.
    max_heavy_jobs: int = 2
    # Largest request body the server accepts, in bytes. The biggest upload is 5 MB, plus the form around it.
    max_request_bytes: int = 6 * 1024 * 1024
    # Largest body for restoring a browser's saved copy of its data (profile, jobs and tailored resumes together).
    max_backup_bytes: int = 16 * 1024 * 1024
    # How many proxies sit between the visitor and this server (0 = none, so X-Forwarded-For is ignored).
    # With nginx in front (docker compose) this is 1. Only set it when a proxy really adds that header,
    # because a visitor can send the header too.
    trusted_proxy_hops: int = 0

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        """ALLOWED_ORIGINS is a comma-separated string; split it into a list."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def gemini_models(self) -> list[str]:
        """The main model followed by the fallbacks, without blanks or repeats."""
        chain: list[str] = []
        for name in [self.gemini_model, *self.gemini_fallback_models.split(",")]:
            name = name.strip()
            if name and name not in chain:
                chain.append(name)
        return chain


@lru_cache
def get_settings() -> Settings:
    """Create the settings once and reuse them."""
    return Settings()
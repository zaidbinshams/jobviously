from functools import lru_cache
from pathlib import Path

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
    allowed_origins: str = "http://localhost:5173"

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
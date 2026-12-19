"""Thin wrapper around Gemini that always hands back a validated Pydantic object.

The LLM proposes, our code verifies: Gemini is asked for JSON matching a
schema, and the reply is then re-validated with Pydantic. If the reply does not
validate, it gets one more try with the validation errors fed back.
"""

from functools import lru_cache
from typing import TypeVar

from fastapi import Request
from fastapi.responses import JSONResponse
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.config import get_settings

T = TypeVar("T", bound=BaseModel)

MAX_ATTEMPTS = 2  # first try + one retry with the errors fed back
TIMEOUT_MS = 60_000  # give up on a single Gemini call after 60 seconds


class GeminiError(Exception):
    """A Gemini problem, with a message that is safe to show the user."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


async def gemini_error_handler(request: Request, exc: GeminiError) -> JSONResponse:
    """Turn a GeminiError raised anywhere into a clean JSON error response."""
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@lru_cache
def get_client() -> genai.Client:
    """Create the Gemini client once. The API key never leaves the backend."""
    api_key = get_settings().gemini_api_key
    if not api_key:
        raise GeminiError("GEMINI_API_KEY is not set on the server.", 503)
    return genai.Client(
        api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_MS)
    )


def _call_gemini(
    client: genai.Client,
    contents: str,
    config: types.GenerateContentConfig,
) -> str:
    """One request to Gemini. Returns the reply text ('' if there was none)."""
    try:
        response = client.models.generate_content(
            model=get_settings().gemini_model,
            contents=contents,
            config=config,
        )
    except errors.APIError as exc:
        if exc.code == 429:
            raise GeminiError(
                "Gemini's free-tier rate limit was reached. "
                "Wait a minute and try again.",
                429,
            ) from exc
        if exc.code in (400, 401, 403, 404):
            raise GeminiError(
                "Gemini rejected the request. Check the API key and model name.",
                502,
            ) from exc
        raise GeminiError("Gemini had a problem. Please try again.", 502) from exc
    except Exception as exc:  # timeouts, network errors...
        raise GeminiError("Could not reach Gemini. Please try again.", 502) from exc
    return response.text or ""


def _describe(exc: ValidationError) -> str:
    """Short, readable list of what was wrong (at most five problems)."""
    lines = []
    for error in exc.errors()[:5]:
        where = ".".join(str(part) for part in error["loc"]) or "(root)"
        lines.append(f"- {where}: {error['msg']}")
    return "\n".join(lines)


def generate_structured(
    prompt: str,
    schema: type[T],
    *,
    system_instruction: str | None = None,
    temperature: float = 0.2,
    client: genai.Client | None = None,
) -> T:
    """Ask Gemini for JSON matching `schema` and return it as a validated object."""
    client = client or get_client()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
    )

    contents = prompt
    for _ in range(MAX_ATTEMPTS):
        text = _call_gemini(client, contents, config)
        try:
            return schema.model_validate_json(text)
        except ValidationError as exc:
            problems = _describe(exc)
        contents = (
            f"{prompt}\n\n---\n"
            "Your previous reply was rejected because it did not match the "
            f"required format:\n{problems}\n"
            "Reply again with corrected JSON only."
        )

    raise GeminiError(
        "Gemini returned a reply that did not match the expected format. "
        "Please try again.",
        502,
    )
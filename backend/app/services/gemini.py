"""Thin wrapper around Gemini that always hands back a validated Pydantic object.

The LLM proposes, our code verifies: Gemini is asked for JSON matching a
schema, and the reply is then re-validated with Pydantic. If the reply does not
validate, it gets one more try with the validation errors fed back.

Gemini itself can be busy or rate limited. Transient server errors are retried
with a growing wait, and if a model keeps failing the next model in the fallback chain
(GEMINI_FALLBACK_MODELS) is tried.
"""

import logging
import time
from functools import lru_cache
from typing import TypeVar

from fastapi import Request
from fastapi.responses import JSONResponse
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.config import get_settings

logger = logging.getLogger("jobviously.gemini")

T = TypeVar("T", bound=BaseModel)

MAX_ATTEMPTS = 2  # first try + one retry with the errors fed back
TIMEOUT_MS = 60_000  # give up on a single Gemini call after 60 seconds
SERVER_ERROR_RETRIES = 2  # extra tries on the same model after a 500/502/503
RETRY_DELAY_S = 1.5
HARD_FAILURES = (400, 401, 403)  # our request or key is wrong: no model will help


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
    contents: "str | list[types.Part | str]",
    config: types.GenerateContentConfig,
) -> str:
    """Ask Gemini, walking down the model chain if a model keeps failing.

    Returns the reply text ('' if there was none). Every failure is logged with
    its real HTTP status, because the message shown to the user is deliberately
    short.
    """
    models = get_settings().gemini_models
    last_error: GeminiError | None = None

    for model in models:
        for attempt in range(1 + SERVER_ERROR_RETRIES):
            try:
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except errors.APIError as exc:
                code = exc.code
                logger.warning(
                    "Gemini call failed: model=%s attempt=%d http=%s status=%s "
                    "message=%s",
                    model,
                    attempt + 1,
                    code,
                    exc.status,
                    exc.message,
                )
                if code in HARD_FAILURES:
                    raise GeminiError(
                        f"Gemini rejected the request (HTTP {code}). "
                        "Check the API key.",
                        502,
                    ) from exc
                if code == 429:
                    last_error = GeminiError(
                        "Gemini's free-tier rate limit was reached. "
                        "Wait a minute and try again.",
                        429,
                    )
                    break  # this model's quota is used up: try the next model
                if code == 404:
                    last_error = GeminiError(
                        f"Gemini could not find the model '{model}'. "
                        "Check GEMINI_MODEL and GEMINI_FALLBACK_MODELS.",
                        502,
                    )
                    break
                if code == 504:
                    last_error = GeminiError(
                        "Gemini took too long to answer (HTTP 504). "
                        "Please try again.",
                        504,
                    )
                    break  # retrying the same model would hit the same deadline
                if code >= 500:
                    last_error = GeminiError(
                        f"Gemini is temporarily unavailable (HTTP {code}). "
                        "Please try again in a minute.",
                        503,
                    )
                    if attempt < SERVER_ERROR_RETRIES:
                        time.sleep(RETRY_DELAY_S * 2**attempt)
                        continue
                    break
                last_error = GeminiError(
                    f"Gemini returned an unexpected error (HTTP {code}).", 502
                )
                break
            except Exception as exc:  # timeouts, network errors...
                logger.warning(
                    "Gemini call failed: model=%s attempt=%d error=%s: %s",
                    model,
                    attempt + 1,
                    type(exc).__name__,
                    exc,
                )
                last_error = GeminiError(
                    "Could not reach Gemini. Please try again.", 502
                )
                break
            else:
                if model != models[0]:
                    logger.warning("Answered by fallback model %s", model)
                return response.text or ""

    raise last_error  # the loop only ends after a failure, so this is set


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


def transcribe(
    data: bytes,
    mime_type: str,
    instruction: str,
    *,
    client: genai.Client | None = None,
) -> str:
    """Ask Gemini to read a file (an image or a PDF) and reply with plain text.

    Used for scans and photos, which have no text for ordinary code to extract.
    Returns '' if Gemini replied with nothing.
    """
    client = client or get_client()
    config = types.GenerateContentConfig(temperature=0.0)
    contents = [types.Part.from_bytes(data=data, mime_type=mime_type), instruction]
    return _call_gemini(client, contents, config).strip()
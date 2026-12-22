"""Tests for the Gemini wrapper. A fake client stands in for the real API,
so these tests are free, fast and need no API key."""

import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import errors
from pydantic import BaseModel, ConfigDict

from app.config import Settings
from app.services import gemini
from app.services.gemini import (
    MAX_ATTEMPTS,
    SERVER_ERROR_RETRIES,
    GeminiError,
    gemini_error_handler,
    generate_structured,
)


class Person(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    skills: list[str]


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    """Plays back scripted replies. A reply that is an Exception gets raised."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return FakeResponse(reply)


class FakeClient:
    def __init__(self, replies):
        self.models = FakeModels(replies)

    @property
    def models_used(self):
        return [call["model"] for call in self.models.calls]


GOOD = '{"name": "Ada", "skills": ["Python", "Rust"]}'
ATTEMPTS = 1 + SERVER_ERROR_RETRIES  # tries per model for a transient 5xx


def server_error(code=503, status="UNAVAILABLE", message="The model is overloaded."):
    return errors.ServerError(
        code, {"error": {"code": code, "message": message, "status": status}}
    )


def client_error(code, message="problem"):
    return errors.ClientError(code, {"error": {"message": message}})


def use_models(monkeypatch, main="primary-model", fallbacks="backup-model"):
    """Configure a main model and a fallback chain for one test."""
    settings = Settings(
        _env_file=None,
        gemini_api_key="test-key",
        gemini_model=main,
        gemini_fallback_models=fallbacks,
    )
    monkeypatch.setattr(gemini, "get_settings", lambda: settings)


# --- parsing and validation ---


def test_valid_json_is_parsed_into_the_model():
    client = FakeClient([GOOD])
    person = generate_structured("Extract", Person, client=client)
    assert person == Person(name="Ada", skills=["Python", "Rust"])
    assert len(client.models.calls) == 1


def test_request_asks_for_json_matching_the_schema():
    client = FakeClient([GOOD])
    generate_structured(
        "Extract", Person, system_instruction="Be literal.", client=client
    )
    call = client.models.calls[0]
    assert call["model"] == "primary-model"
    assert call["contents"] == "Extract"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema == Person.model_json_schema()
    assert call["config"].system_instruction == "Be literal."


def test_invalid_json_is_retried_with_the_error_fed_back():
    client = FakeClient(["this is not json", GOOD])
    person = generate_structured("Extract", Person, client=client)
    assert person.name == "Ada"
    assert len(client.models.calls) == 2
    retry_prompt = client.models.calls[1]["contents"]
    assert retry_prompt.startswith("Extract")
    assert "rejected" in retry_prompt


def test_wrong_shape_is_retried_and_names_the_bad_field():
    client = FakeClient(['{"name": "Ada"}', GOOD])
    generate_structured("Extract", Person, client=client)
    assert "skills" in client.models.calls[1]["contents"]


def test_unknown_fields_are_rejected_then_retried():
    client = FakeClient(['{"name": "Ada", "skills": [], "invented": 1}', GOOD])
    person = generate_structured("Extract", Person, client=client)
    assert person.name == "Ada"
    assert len(client.models.calls) == 2


def test_empty_reply_is_retried():
    client = FakeClient(["", GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"


def test_gives_up_after_max_attempts():
    client = FakeClient(["nope"] * MAX_ATTEMPTS)
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502
    assert len(client.models.calls) == MAX_ATTEMPTS


# --- errors from Gemini itself ---


def test_rate_limit_maps_to_429_without_retrying():
    client = FakeClient([client_error(429, "quota")])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 429
    assert len(client.models.calls) == 1


def test_bad_key_maps_to_502_without_leaking_details():
    client = FakeClient([client_error(403, "key AIza-secret is bad")])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502
    assert "HTTP 403" in str(exc_info.value)
    assert "AIza-secret" not in str(exc_info.value)


def test_persistent_server_error_maps_to_503_after_retries():
    client = FakeClient([server_error(500, "INTERNAL")] * ATTEMPTS)
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 503
    assert "HTTP 500" in str(exc_info.value)
    assert client.models_used == ["primary-model"] * ATTEMPTS


def test_network_failure_maps_to_502():
    client = FakeClient([TimeoutError("timed out")])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502


def test_missing_api_key_gives_503(monkeypatch):
    monkeypatch.setattr(
        gemini, "get_settings", lambda: Settings(_env_file=None, gemini_api_key="")
    )
    gemini.get_client.cache_clear()
    with pytest.raises(GeminiError) as exc_info:
        gemini.get_client()
    assert exc_info.value.status_code == 503


def test_gemini_error_becomes_a_clean_json_response():
    app = FastAPI()
    app.add_exception_handler(GeminiError, gemini_error_handler)

    @app.get("/boom")
    def boom():
        raise GeminiError("Try again later.", 429)

    response = TestClient(app).get("/boom")
    assert response.status_code == 429
    assert response.json() == {"detail": "Try again later."}


# --- retry and fallback models ---


def test_a_brief_503_is_retried_on_the_same_model(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([server_error(503), GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used == ["primary-model", "primary-model"]


def test_a_longer_overload_is_ridden_out_with_more_retries(monkeypatch):
    use_models(monkeypatch, fallbacks="")
    client = FakeClient([server_error(503)] * SERVER_ERROR_RETRIES + [GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used == ["primary-model"] * ATTEMPTS


def test_waits_between_retries_get_longer(monkeypatch):
    waits = []
    monkeypatch.setattr(gemini.time, "sleep", waits.append)
    monkeypatch.setattr(gemini, "RETRY_DELAY_S", 1.5)
    client = FakeClient([server_error(503)] * SERVER_ERROR_RETRIES + [GOOD])
    generate_structured("Extract", Person, client=client)
    assert waits == [1.5, 3.0][:SERVER_ERROR_RETRIES]


def test_fallback_model_answers_when_the_main_model_keeps_failing(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([server_error(503)] * ATTEMPTS + [GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used == ["primary-model"] * ATTEMPTS + ["backup-model"]


def test_rate_limit_skips_straight_to_the_next_model(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([client_error(429), GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used == ["primary-model", "backup-model"]


def test_unknown_model_falls_through_to_the_next_one(monkeypatch):
    use_models(monkeypatch, fallbacks="typo-model, backup-model")
    client = FakeClient([server_error(503)] * ATTEMPTS + [client_error(404), GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used[-2:] == ["typo-model", "backup-model"]


def test_unknown_model_with_no_fallback_names_the_setting(monkeypatch):
    use_models(monkeypatch, fallbacks="")
    client = FakeClient([client_error(404)])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert "GEMINI_MODEL" in str(exc_info.value)


def test_deadline_exceeded_is_not_retried_on_the_same_model(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([server_error(504, "DEADLINE_EXCEEDED"), GOOD])
    assert generate_structured("Extract", Person, client=client).name == "Ada"
    assert client.models_used == ["primary-model", "backup-model"]


def test_bad_key_does_not_try_other_models(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([client_error(403)])
    with pytest.raises(GeminiError):
        generate_structured("Extract", Person, client=client)
    assert client.models_used == ["primary-model"]


def test_every_model_rate_limited_reports_429(monkeypatch):
    use_models(monkeypatch)
    client = FakeClient([client_error(429), client_error(429)])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 429
    assert client.models_used == ["primary-model", "backup-model"]


def test_failures_are_logged_with_the_real_http_status(caplog):
    client = FakeClient([server_error(503)] * ATTEMPTS)
    with caplog.at_level(logging.WARNING, logger="jobviously.gemini"):
        with pytest.raises(GeminiError):
            generate_structured("Extract", Person, client=client)
    assert "model=primary-model" in caplog.text
    assert "http=503" in caplog.text
    assert "UNAVAILABLE" in caplog.text


def test_model_chain_drops_blanks_and_repeats():
    settings = Settings(
        _env_file=None, gemini_model="a", gemini_fallback_models=" b, a ,,c"
    )
    assert settings.gemini_models == ["a", "b", "c"]


# --- transcribe (reading a scan or photo) -----------------------------------


def test_transcribe_sends_the_file_and_the_instruction_and_returns_the_text():
    client = FakeClient(["  Backend Engineer\n- Python  "])

    text = gemini.transcribe(b"%PDF-bytes", "application/pdf", "Copy the text.", client=client)

    assert text == "Backend Engineer\n- Python"
    sent = client.models.calls[0]["contents"]
    assert len(sent) == 2
    assert sent[0].inline_data.mime_type == "application/pdf"
    assert sent[0].inline_data.data == b"%PDF-bytes"
    assert sent[1] == "Copy the text."
    # Copying text should not be creative.
    assert client.models.calls[0]["config"].temperature == 0.0


def test_transcribe_gives_an_empty_string_when_gemini_says_nothing():
    assert gemini.transcribe(b"x", "image/png", "Copy.", client=FakeClient([None])) == ""


def test_transcribe_uses_the_same_retries_and_fallbacks_as_other_calls(monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda _s: None)
    error = errors.ServerError(503, {"error": {"message": "busy", "status": "UNAVAILABLE"}})
    client = FakeClient([error, "Backend Engineer"])

    assert gemini.transcribe(b"x", "image/png", "Copy.", client=client) == "Backend Engineer"
    assert len(client.models.calls) == 2
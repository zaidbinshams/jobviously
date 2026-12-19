"""Tests for the Gemini wrapper. A fake client stands in for the real API,
so these tests are free, fast and need no API key."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import errors
from pydantic import BaseModel, ConfigDict

from app.config import Settings, get_settings
from app.services import gemini
from app.services.gemini import (
    MAX_ATTEMPTS,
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


GOOD = '{"name": "Ada", "skills": ["Python", "Rust"]}'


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
    assert call["model"] == get_settings().gemini_model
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


def test_rate_limit_maps_to_429_without_retrying():
    client = FakeClient([errors.ClientError(429, {"error": {"message": "quota"}})])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 429
    assert len(client.models.calls) == 1


def test_bad_key_maps_to_502_without_leaking_details():
    client = FakeClient(
        [errors.ClientError(403, {"error": {"message": "key AIza-secret is bad"}})]
    )
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502
    assert "AIza-secret" not in str(exc_info.value)


def test_server_error_maps_to_502():
    client = FakeClient([errors.ServerError(500, {"error": {"message": "boom"}})])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502


def test_network_failure_maps_to_502():
    client = FakeClient([TimeoutError("timed out")])
    with pytest.raises(GeminiError) as exc_info:
        generate_structured("Extract", Person, client=client)
    assert exc_info.value.status_code == 502


def test_missing_api_key_gives_503(monkeypatch):
    monkeypatch.setattr(
        gemini, "get_settings", lambda: Settings(gemini_api_key="")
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
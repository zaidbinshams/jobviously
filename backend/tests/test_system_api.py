"""Tests for the small system endpoints: the address check used after deploying, and CORS on refusals."""

from app import limits
from app.config import Settings


def use_settings(monkeypatch, **overrides):
    settings = Settings(_env_file=None, **overrides)
    monkeypatch.setattr(limits, "get_settings", lambda: settings)


def test_the_address_check_shows_the_connection_when_no_proxy_is_trusted(client, monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=0)

    body = client.get("/api/client-address", headers={"X-Forwarded-For": "6.6.6.6"}).json()

    assert body["address"] == body["connection"]
    assert body["forwarded_for"] == "6.6.6.6"
    assert body["trusted_proxy_hops"] == 0


def test_the_address_check_ignores_a_made_up_forwarded_address(client, monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=1)

    body = client.get("/api/client-address", headers={"X-Forwarded-For": "6.6.6.6, 203.0.113.9"}).json()

    assert body["address"] == "203.0.113.9"


def test_the_address_check_needs_no_session(client):
    assert client.get("/api/client-address").status_code == 200


def test_a_too_large_upload_refusal_can_still_be_read_by_another_site(client):
    origin = "http://localhost:5173"  # the default allowed origin
    response = client.post(
        "/api/profile/import/text",
        content=b"x",
        headers={"Origin": origin, "Content-Length": str(50 * 1024 * 1024), "Content-Type": "application/pdf"},
    )

    assert response.status_code == 413
    assert response.headers["access-control-allow-origin"] == origin
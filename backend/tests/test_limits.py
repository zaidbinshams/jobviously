"""Tests for the limits that protect a free public demo: rate limits, the daily AI cap, the busy answer, client IPs."""

import threading

import pytest
from pdf_helpers import make_pdf

from app import limits
from app.config import Settings

SESSION = {"X-Session-Id": "test-session-0001"}
RESUME_LINES = ["Jane Doe", "Software engineer with Python and React experience at Acme Corp in Pune."]


def use_settings(monkeypatch, **overrides):
    settings = Settings(_env_file=None, **overrides)
    monkeypatch.setattr(limits, "get_settings", lambda: settings)
    return settings


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


# --- The counter itself ---


def test_a_rule_allows_its_limit_and_then_says_how_long_to_wait():
    clock = FakeClock()
    counter = limits.RateLimiter(clock)
    rule = limits.Rule("a", 2, 60)

    assert counter.hit([rule]) is None
    clock.now += 10
    assert counter.hit([rule]) is None
    clock.now += 10
    blocked = counter.hit([rule])

    assert blocked is not None
    assert blocked.key == "a"
    assert blocked.wait_s == pytest.approx(40)  # the first use leaves the 60 second window 40 seconds from now


def test_a_rule_frees_up_when_old_uses_leave_the_window():
    clock = FakeClock()
    counter = limits.RateLimiter(clock)
    rule = limits.Rule("a", 1, 60)
    counter.hit([rule])

    clock.now += 61

    assert counter.hit([rule]) is None


def test_keys_are_counted_separately():
    counter = limits.RateLimiter(FakeClock())

    assert counter.hit([limits.Rule("a", 1, 60)]) is None
    assert counter.hit([limits.Rule("b", 1, 60)]) is None


def test_a_refused_use_is_not_counted_against_the_other_rules():
    counter = limits.RateLimiter(FakeClock())
    everyone = limits.Rule("everyone", 5, 60)
    counter.hit([limits.Rule("me", 1, 60), everyone])

    assert counter.hit([limits.Rule("me", 1, 60), everyone]).key == "me"

    # Only the first use was counted against "everyone", so four more fit.
    assert all(counter.hit([limits.Rule(f"other{n}", 1, 60), everyone]) is None for n in range(4))
    assert counter.hit([limits.Rule("other9", 1, 60), everyone]).key == "everyone"


def test_idle_keys_are_forgotten_when_too_many_are_remembered(monkeypatch):
    monkeypatch.setattr(limits, "MAX_KEYS", 3)
    clock = FakeClock()
    counter = limits.RateLimiter(clock)
    for n in range(3):
        counter.hit([limits.Rule(f"old{n}", 1, 60)])

    clock.now += limits.DAY_S + 1
    counter.hit([limits.Rule("new1", 1, 60)])

    assert set(counter._hits) == {"new1"}


# --- Who is asking ---


class FakeRequest:
    def __init__(self, forwarded=None, peer="10.0.0.1"):
        self.headers = {} if forwarded is None else {"x-forwarded-for": forwarded}
        self.client = type("Client", (), {"host": peer})()


def test_the_forwarded_header_is_ignored_when_no_proxy_is_trusted(monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=0)

    assert limits.client_ip(FakeRequest("1.2.3.4")) == "10.0.0.1"


def test_with_one_trusted_proxy_the_last_address_is_used_so_a_faked_one_does_not_count(monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=1)

    assert limits.client_ip(FakeRequest("6.6.6.6, 203.0.113.9")) == "203.0.113.9"


def test_with_two_trusted_proxies_the_second_to_last_address_is_used(monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=2)

    assert limits.client_ip(FakeRequest("6.6.6.6, 203.0.113.9, 172.16.0.5")) == "203.0.113.9"


def test_fewer_addresses_than_trusted_proxies_uses_the_first(monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=3)

    assert limits.client_ip(FakeRequest("203.0.113.9")) == "203.0.113.9"


def test_no_forwarded_header_falls_back_to_the_connection(monkeypatch):
    use_settings(monkeypatch, trusted_proxy_hops=1)

    assert limits.client_ip(FakeRequest(None)) == "10.0.0.1"


# --- On the real endpoints ---


@pytest.fixture
def no_ai():
    """The tests below use the text-reading endpoint, which is limited like the AI ones but never calls Gemini."""


def import_resume(client, headers=None):
    return client.post(
        "/api/profile/import/text",
        files={"file": ("cv.pdf", make_pdf(RESUME_LINES), "application/pdf")},
        headers=headers or {},
    )


def test_an_ai_endpoint_refuses_after_the_hourly_limit_with_a_plain_message(client, monkeypatch, no_ai):
    use_settings(monkeypatch, rate_ai_per_hour=2)

    assert import_resume(client).status_code == 200
    assert import_resume(client).status_code == 200
    refused = import_resume(client)

    assert refused.status_code == 429
    assert "try again in about" in refused.json()["detail"]
    assert int(refused.headers["Retry-After"]) > 0


def test_each_visitor_has_their_own_hourly_limit(client, monkeypatch, no_ai):
    use_settings(monkeypatch, rate_ai_per_hour=1, trusted_proxy_hops=1)

    assert import_resume(client, {"X-Forwarded-For": "203.0.113.1"}).status_code == 200
    assert import_resume(client, {"X-Forwarded-For": "203.0.113.1"}).status_code == 429
    assert import_resume(client, {"X-Forwarded-For": "203.0.113.2"}).status_code == 200


def test_a_visitor_cannot_get_a_fresh_limit_by_sending_their_own_forwarded_header(client, monkeypatch, no_ai):
    use_settings(monkeypatch, rate_ai_per_hour=1, trusted_proxy_hops=1)

    # The proxy appends the real address (203.0.113.1), whatever the visitor put before it.
    assert import_resume(client, {"X-Forwarded-For": "9.9.9.1, 203.0.113.1"}).status_code == 200
    assert import_resume(client, {"X-Forwarded-For": "9.9.9.2, 203.0.113.1"}).status_code == 429


def test_the_daily_ai_cap_is_shared_by_everyone_and_says_to_try_tomorrow(client, monkeypatch, no_ai):
    use_settings(monkeypatch, ai_daily_limit=2, trusted_proxy_hops=1)

    assert import_resume(client, {"X-Forwarded-For": "203.0.113.1"}).status_code == 200
    assert import_resume(client, {"X-Forwarded-For": "203.0.113.2"}).status_code == 200
    refused = import_resume(client, {"X-Forwarded-For": "203.0.113.3"})

    assert refused.status_code == 429
    assert "try again tomorrow" in refused.json()["detail"]


def test_ai_and_build_limits_are_counted_separately(client, monkeypatch, no_ai):
    use_settings(monkeypatch, rate_ai_per_hour=1, rate_build_per_hour=1)
    assert import_resume(client).status_code == 200

    # The AI limit is used up, but a build is a different kind of request.
    assert import_resume(client).status_code == 429
    first = client.get("/api/layout/preview", headers=SESSION)
    second = client.get("/api/layout/preview", headers=SESSION)

    assert first.status_code == 409  # no profile yet: it got past the limit and failed for its own reason
    assert second.status_code == 429


def test_a_request_the_endpoint_would_refuse_anyway_still_counts(client, monkeypatch):
    use_settings(monkeypatch, rate_ai_per_hour=1)

    assert client.post("/api/profile/import/text", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 415
    assert client.post("/api/profile/import/text", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 429


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/api/profile/import"),
        ("post", "/api/profile/import/text"),
        ("post", "/api/jobs/extract-text"),
        ("post", "/api/jobs/anything/tailor"),
        ("post", "/api/layout"),
        ("get", "/api/jobs/anything/tailoring/pdf"),
        ("get", "/api/jobs/anything/tailoring/latex"),
        ("get", "/api/layout/preview"),
    ],
)
def test_every_ai_or_build_endpoint_is_limited(client, monkeypatch, method, path):
    use_settings(monkeypatch, rate_ai_per_hour=1, rate_build_per_hour=1)
    send = getattr(client, method)

    def call():
        return send(path, headers=SESSION, **({"files": {"file": ("a.txt", b"x", "text/plain")}} if method == "post" and "tailor" not in path else {}))

    call()
    assert call().status_code == 429


def test_cheap_endpoints_are_not_limited(client, monkeypatch):
    use_settings(monkeypatch, rate_ai_per_hour=1, rate_build_per_hour=1, ai_daily_limit=1)

    for _ in range(5):
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/profile", headers=SESSION).status_code == 404
        assert client.get("/api/jobs", headers=SESSION).status_code == 200


# --- Heavy jobs at once ---


def test_when_no_heavy_slot_frees_up_the_server_says_it_is_busy(client, monkeypatch):
    monkeypatch.setattr(limits, "_slots", threading.Semaphore(0))
    monkeypatch.setattr(limits, "SLOT_WAIT_S", 0.01)

    response = client.get("/api/layout/preview", headers=SESSION)

    assert response.status_code == 503
    assert "busy" in response.json()["detail"]
    assert response.headers["Retry-After"] == "30"


def test_the_heavy_slot_is_given_back_after_each_request(client, monkeypatch, no_ai):
    monkeypatch.setattr(limits, "_slots", threading.Semaphore(1))
    monkeypatch.setattr(limits, "SLOT_WAIT_S", 0.01)

    for _ in range(3):
        assert import_resume(client).status_code == 200


def test_the_heavy_slot_is_given_back_even_when_the_request_fails(client, monkeypatch):
    monkeypatch.setattr(limits, "_slots", threading.Semaphore(1))
    monkeypatch.setattr(limits, "SLOT_WAIT_S", 0.01)

    for _ in range(3):
        assert client.post("/api/profile/import/text", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 415
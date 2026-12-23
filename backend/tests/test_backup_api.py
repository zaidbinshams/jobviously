"""Tests for the snapshot a browser keeps of its data, and for putting it back after a server reset."""

import pytest
from latex_samples import PROFILE, resume

from app.deps import get_conn
from app.main import app
from app.schemas.backup import MAX_TAILORINGS
from app.services import skill_choices, tailoring_store

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}
DESCRIPTION = "Requirements:\n- Python and FastAPI\n- Docker and SQL\n"


@pytest.fixture
def conn(client):
    connections = app.dependency_overrides[get_conn]()
    connection = next(connections)
    yield connection
    connections.close()


def add_job(client, title, headers=SESSION):
    return client.post("/api/jobs", json={"title": title, "company": "Acme", "text": DESCRIPTION}, headers=headers).json()["id"]


def fill(client, conn, headers=SESSION):
    """A profile, two jobs (one with a skill choice and two tailored versions)."""
    client.put("/api/profile", json=PROFILE, headers=headers)
    first = add_job(client, "Backend Engineer", headers)
    second = add_job(client, "Data Engineer", headers)
    skill_choices.set_choice(conn, first, "docker", "this_job")
    tailoring_store.save(conn, first, resume(overview="first"))
    tailoring_store.save(conn, first, resume(overview="second"))
    return first, second


def test_an_empty_session_exports_an_empty_snapshot(client):
    body = client.get("/api/session/export", headers=SESSION).json()

    assert body["version"] == 1
    assert body["profile"] is None
    assert body["jobs"] == []


def test_the_snapshot_holds_the_profile_jobs_choices_and_versions(client, conn):
    first, second = fill(client, conn)

    body = client.get("/api/session/export", headers=SESSION).json()

    assert body["profile"]["contact"]["name"] == "Jane Q. Doe"
    assert [job["id"] for job in body["jobs"]] == [first, second]  # oldest first
    assert body["jobs"][0]["skill_choices"] == {"docker": "this_job"}
    assert [v["resume"]["overview"] for v in body["jobs"][0]["tailorings"]] == ["first", "second"]
    assert body["jobs"][1]["tailorings"] == []


def test_the_snapshot_holds_only_this_sessions_data(client, conn):
    fill(client, conn)
    client.put("/api/profile", json=PROFILE, headers=OTHER_SESSION)
    add_job(client, "Someone else's job", OTHER_SESSION)

    body = client.get("/api/session/export", headers=SESSION).json()

    assert [job["title"] for job in body["jobs"]] == ["Backend Engineer", "Data Engineer"]


def test_restoring_puts_everything_back_as_it_was_after_a_reset(client, conn):
    first, second = fill(client, conn)
    snapshot = client.get("/api/session/export", headers=SESSION).json()
    before_list = client.get("/api/jobs", headers=SESSION).json()
    client.delete("/api/session", headers=SESSION)  # what a server reset looks like to this session

    response = client.put("/api/session/restore", json=snapshot, headers=SESSION)

    assert response.status_code == 204
    assert client.get("/api/profile", headers=SESSION).json()["contact"]["name"] == "Jane Q. Doe"
    assert client.get("/api/jobs", headers=SESSION).json() == before_list  # same ids, order and dates
    assert client.get(f"/api/jobs/{first}", headers=SESSION).json()["text"] == DESCRIPTION.strip()
    assert client.get("/api/session/export", headers=SESSION).json()["jobs"] == snapshot["jobs"]
    latest = client.get(f"/api/jobs/{first}/tailoring", headers=SESSION).json()
    assert latest["resume"]["overview"] == "second"
    assert [v["id"] for v in client.get(f"/api/jobs/{first}/tailorings", headers=SESSION).json()] == [
        v["id"] for v in reversed(snapshot["jobs"][0]["tailorings"])
    ]


def test_restoring_a_snapshot_with_only_a_profile_works(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    snapshot = client.get("/api/session/export", headers=SESSION).json()
    client.delete("/api/session", headers=SESSION)

    assert client.put("/api/session/restore", json=snapshot, headers=SESSION).status_code == 204
    assert client.get("/api/profile", headers=SESSION).status_code == 200


def test_a_restore_never_overwrites_saved_work(client, conn):
    fill(client, conn)
    snapshot = client.get("/api/session/export", headers=SESSION).json()

    response = client.put("/api/session/restore", json=snapshot, headers=SESSION)

    assert response.status_code == 409
    assert "already has saved data" in response.json()["detail"]


def test_a_session_with_only_a_job_counts_as_having_data(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    snapshot = client.get("/api/session/export", headers=SESSION).json()
    client.delete("/api/session", headers=SESSION)
    add_job(client, "New job")

    assert client.put("/api/session/restore", json=snapshot, headers=SESSION).status_code == 409


def test_a_clash_with_someone_elses_ids_saves_nothing(client, conn):
    fill(client, conn, OTHER_SESSION)
    snapshot = client.get("/api/session/export", headers=OTHER_SESSION).json()

    response = client.put("/api/session/restore", json=snapshot, headers=SESSION)

    assert response.status_code == 409
    assert client.get("/api/profile", headers=SESSION).status_code == 404  # not even the profile was kept
    assert client.get("/api/jobs", headers=SESSION).json() == []


def test_a_snapshot_that_does_not_fit_the_rules_is_refused_and_nothing_is_saved(client):
    bad = {"version": 1, "saved_at": "2026-01-01T00:00:00Z", "profile": PROFILE, "jobs": [
        {"id": "abc123456789", "title": "", "company": "", "text": "too short", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
    ]}

    assert client.put("/api/session/restore", json=bad, headers=SESSION).status_code == 422
    assert client.get("/api/profile", headers=SESSION).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"version": 2},
        {"extra": 1},
        {"jobs": [{}] * 51},
    ],
)
def test_unknown_versions_extra_fields_and_too_many_jobs_are_refused(client, change):
    snapshot = {"version": 1, "saved_at": "2026-01-01T00:00:00Z", "profile": None, "jobs": [], **change}

    assert client.put("/api/session/restore", json=snapshot, headers=SESSION).status_code == 422


def test_job_ids_must_look_like_ids(client):
    job = {"id": "../../etc", "title": "x", "company": "", "text": DESCRIPTION, "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
    snapshot = {"version": 1, "saved_at": "2026-01-01T00:00:00Z", "profile": None, "jobs": [job]}

    assert client.put("/api/session/restore", json=snapshot, headers=SESSION).status_code == 422


def test_restoring_is_limited_per_visitor(client, monkeypatch):
    from app import limits

    monkeypatch.setattr(limits, "RESTORES_PER_HOUR", 2)
    empty = {"version": 1, "saved_at": "2026-01-01T00:00:00Z", "profile": None, "jobs": []}

    assert client.put("/api/session/restore", json=empty, headers=SESSION).status_code == 204
    assert client.put("/api/session/restore", json=empty, headers=SESSION).status_code == 204
    assert client.put("/api/session/restore", json=empty, headers=SESSION).status_code == 429


def test_a_restore_may_be_bigger_than_an_upload_but_not_unlimited(client):
    from app.config import get_settings

    settings = get_settings()
    over_upload_limit = settings.max_request_bytes + 1024
    ok = client.put(
        "/api/session/restore",
        content=b" " * over_upload_limit,
        headers={**SESSION, "Content-Type": "application/json"},
    )
    too_big = client.put(
        "/api/session/restore",
        content=b"x",
        headers={**SESSION, "Content-Type": "application/json", "Content-Length": str(settings.max_backup_bytes + 1)},
    )

    assert ok.status_code == 422  # it was read (and found to be invalid JSON), not refused for size
    assert too_big.status_code == 413


def test_the_snapshot_keeps_as_many_versions_as_the_store_does():
    assert MAX_TAILORINGS == tailoring_store.MAX_VERSIONS


def test_export_and_restore_need_a_session_id(client):
    assert client.get("/api/session/export").status_code in (400, 422)
    assert client.put("/api/session/restore", json={}).status_code in (400, 422)
"""Tests for erasing everything stored for one session."""

from latex_samples import PROFILE

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}
DESCRIPTION = "Requirements:\n- Python and FastAPI\n"


def fill(client, headers):
    client.put("/api/profile", json=PROFILE, headers=headers)
    job = client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=headers)
    return job.json()["id"]


def test_erasing_removes_the_profile_and_the_jobs(client):
    fill(client, SESSION)

    response = client.delete("/api/session", headers=SESSION)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/api/profile", headers=SESSION).status_code == 404
    assert client.get("/api/jobs", headers=SESSION).json() == []


def test_erasing_leaves_other_sessions_alone(client):
    fill(client, SESSION)
    other_job = fill(client, OTHER_SESSION)

    client.delete("/api/session", headers=SESSION)

    assert client.get("/api/profile", headers=OTHER_SESSION).status_code == 200
    assert [job["id"] for job in client.get("/api/jobs", headers=OTHER_SESSION).json()] == [other_job]


def test_erasing_when_nothing_is_stored_is_fine(client):
    assert client.delete("/api/session", headers=SESSION).status_code == 204
    assert client.delete("/api/session", headers=SESSION).status_code == 204


def test_erasing_needs_a_session_id(client):
    assert client.delete("/api/session").status_code in (400, 422)


def test_erasing_also_removes_skill_choices_tailorings_and_the_layout(client):
    from app.deps import get_conn
    from app.main import app
    from app.services import tailoring_store
    from latex_samples import resume

    job_id = fill(client, SESSION)
    connections = app.dependency_overrides[get_conn]()
    conn = next(connections)
    tailoring_store.save(conn, job_id, resume())
    conn.execute(
        "INSERT INTO layouts (session_id, name, template, pages, notes_json, left_out_json, created_at) VALUES (?,?,?,?,?,?,?)",
        (SESSION["X-Session-Id"], "x", "t", 1, "[]", "[]", "2026-01-01T00:00:00+00:00"),
    )
    conn.commit()

    client.delete("/api/session", headers=SESSION)

    for table in ("profile", "jobs", "job_skill_choices", "tailorings", "layouts"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0, table
    connections.close()
"""Tests for keeping several tailored versions of one job. Gemini and the LaTeX compiler are not used."""

import pytest
from latex_samples import PROFILE, RESUME, resume

from app.deps import get_conn
from app.main import app
from app.services import tailoring, tailoring_store

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}
DESCRIPTION = "Requirements:\n- Python and FastAPI\n"


@pytest.fixture
def conn(client):
    """A connection to the same throwaway database the client uses."""
    connections = app.dependency_overrides[get_conn]()
    connection = next(connections)
    yield connection
    connections.close()


def make_job(client, headers=SESSION):
    client.put("/api/profile", json=PROFILE, headers=headers)
    return client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=headers).json()["id"]


def version(note: str, award: str = "Won a hackathon"):
    """A resume that differs from the others in the AI's note and in one achievement."""
    return resume(overview=note, achievements=[award])


# --- The store ---


def test_saving_again_keeps_the_earlier_versions(client, conn):
    job_id = make_job(client)
    first = tailoring_store.save(conn, job_id, version("first"))
    second = tailoring_store.save(conn, job_id, version("second"))

    assert [v.id for v in tailoring_store.list_versions(conn, job_id)] == [second.id, first.id]
    assert tailoring_store.get_latest(conn, job_id).id == second.id


def test_the_list_says_how_many_bullets_were_reworded_and_gives_the_note(client, conn):
    job_id = make_job(client)
    changed = {**RESUME, "overview": "Put the API work first."}
    changed["experience"] = [{**RESUME["experience"][0], "bullets": [{**RESUME["experience"][0]["bullets"][0], "changed": True, "reason": "Clearer."}]}]
    tailoring_store.save(conn, job_id, resume(**changed))

    (summary,) = tailoring_store.list_versions(conn, job_id)

    assert summary.bullets_reworded == 1
    assert summary.overview == "Put the API work first."


def test_a_job_keeps_only_the_newest_versions(client, conn):
    job_id = make_job(client)
    ids = [tailoring_store.save(conn, job_id, version(str(n))).id for n in range(tailoring_store.MAX_VERSIONS + 3)]

    kept = [v.id for v in tailoring_store.list_versions(conn, job_id)]

    assert kept == list(reversed(ids[3:]))
    assert len(kept) == tailoring_store.MAX_VERSIONS


def test_one_jobs_versions_do_not_push_out_anothers(client, conn):
    first_job = make_job(client)
    second_job = make_job(client)
    tailoring_store.save(conn, second_job, version("other job"))
    for n in range(tailoring_store.MAX_VERSIONS + 2):
        tailoring_store.save(conn, first_job, version(str(n)))

    assert len(tailoring_store.list_versions(conn, second_job)) == 1


def test_a_version_is_only_found_under_its_own_job(client, conn):
    first_job = make_job(client)
    second_job = make_job(client)
    saved = tailoring_store.save(conn, first_job, version("mine"))

    assert tailoring_store.get(conn, first_job, saved.id).id == saved.id
    assert tailoring_store.get(conn, second_job, saved.id) is None
    assert tailoring_store.delete(conn, second_job, saved.id) is False
    assert tailoring_store.get(conn, first_job, saved.id) is not None


def test_deleting_the_latest_makes_the_one_before_it_the_latest(client, conn):
    job_id = make_job(client)
    first = tailoring_store.save(conn, job_id, version("first"))
    second = tailoring_store.save(conn, job_id, version("second"))

    assert tailoring_store.delete(conn, job_id, second.id) is True

    assert tailoring_store.get_latest(conn, job_id).id == first.id
    assert tailoring_store.delete(conn, job_id, second.id) is False


# --- The API ---


@pytest.fixture
def two_versions(client, monkeypatch):
    """A job that was tailored twice. The AI's answers are replaced by two fixed resumes."""
    job_id = make_job(client)
    answers = iter([version("first answer", "Alpha award"), version("second answer", "Beta award")])
    monkeypatch.setattr(tailoring, "tailor", lambda *a, **k: next(answers))
    first = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()
    second = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()
    return job_id, first, second


def test_tailoring_twice_lists_both_versions_newest_first(client, two_versions):
    job_id, first, second = two_versions

    listed = client.get(f"/api/jobs/{job_id}/tailorings", headers=SESSION).json()

    assert [v["id"] for v in listed] == [second["id"], first["id"]]
    assert [v["overview"] for v in listed] == ["second answer", "first answer"]
    assert set(listed[0]) == {"id", "job_id", "created_at", "bullets_reworded", "overview"}


def test_the_list_is_empty_for_a_job_that_was_not_tailored(client):
    job_id = make_job(client)

    response = client.get(f"/api/jobs/{job_id}/tailorings", headers=SESSION)

    assert response.status_code == 200
    assert response.json() == []


def test_the_latest_endpoint_still_gives_the_newest_version(client, two_versions):
    job_id, _, second = two_versions

    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).json()["id"] == second["id"]


def test_an_earlier_version_can_be_opened(client, two_versions):
    job_id, first, _ = two_versions

    opened = client.get(f"/api/jobs/{job_id}/tailorings/{first['id']}", headers=SESSION).json()

    assert opened["id"] == first["id"]
    assert opened["resume"]["overview"] == "first answer"


def test_an_unknown_version_is_404(client, two_versions):
    job_id, _, _ = two_versions

    assert client.get(f"/api/jobs/{job_id}/tailorings/nope", headers=SESSION).status_code == 404
    assert client.delete(f"/api/jobs/{job_id}/tailorings/nope", headers=SESSION).status_code == 404


def test_deleting_a_version_leaves_the_others(client, two_versions):
    job_id, first, second = two_versions

    assert client.delete(f"/api/jobs/{job_id}/tailorings/{second['id']}", headers=SESSION).status_code == 204

    assert [v["id"] for v in client.get(f"/api/jobs/{job_id}/tailorings", headers=SESSION).json()] == [first["id"]]
    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).json()["id"] == first["id"]
    assert client.get(f"/api/jobs/{job_id}/tailorings/{second['id']}", headers=SESSION).status_code == 404


def test_deleting_the_last_version_leaves_a_job_with_no_result(client, two_versions):
    job_id, first, second = two_versions
    client.delete(f"/api/jobs/{job_id}/tailorings/{second['id']}", headers=SESSION)
    client.delete(f"/api/jobs/{job_id}/tailorings/{first['id']}", headers=SESSION)

    assert client.get(f"/api/jobs/{job_id}/tailorings", headers=SESSION).json() == []
    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).status_code == 404


def test_another_session_cannot_list_open_or_delete_my_versions(client, two_versions):
    job_id, first, _ = two_versions
    client.put("/api/profile", json=PROFILE, headers=OTHER_SESSION)

    assert client.get(f"/api/jobs/{job_id}/tailorings", headers=OTHER_SESSION).status_code == 404
    assert client.get(f"/api/jobs/{job_id}/tailorings/{first['id']}", headers=OTHER_SESSION).status_code == 404
    assert client.delete(f"/api/jobs/{job_id}/tailorings/{first['id']}", headers=OTHER_SESSION).status_code == 404
    assert client.get(f"/api/jobs/{job_id}/tailorings/{first['id']}", headers=SESSION).status_code == 200


def test_deleting_the_job_removes_all_its_versions(client, conn, two_versions):
    job_id, _, _ = two_versions

    client.delete(f"/api/jobs/{job_id}", headers=SESSION)

    assert tailoring_store.list_versions(conn, job_id) == []


def test_a_failed_tailoring_keeps_every_saved_version(client, two_versions, monkeypatch):
    job_id, _, second = two_versions

    def fail(*args, **kwargs):
        raise tailoring.GeminiError("Gemini is down.", 503)

    monkeypatch.setattr(tailoring, "tailor", fail)
    assert client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).status_code >= 400

    assert len(client.get(f"/api/jobs/{job_id}/tailorings", headers=SESSION).json()) == 2
    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).json()["id"] == second["id"]


# --- Downloading a chosen version ---


def test_the_latex_download_uses_the_latest_version_unless_one_is_chosen(client, two_versions):
    job_id, first, second = two_versions

    latest = client.get(f"/api/jobs/{job_id}/tailoring/latex?fit=false", headers=SESSION)
    chosen = client.get(f"/api/jobs/{job_id}/tailoring/latex?fit=false&version={first['id']}", headers=SESSION)
    newest = client.get(f"/api/jobs/{job_id}/tailoring/latex?fit=false&version={second['id']}", headers=SESSION)

    assert "Beta award" in latest.text and "Alpha award" not in latest.text
    assert "Alpha award" in chosen.text and "Beta award" not in chosen.text
    assert newest.text == latest.text


def test_the_pdf_download_can_use_an_earlier_version(client, two_versions, monkeypatch):
    from app.services import latex_compile
    from app.services.latex_compile import CompiledPdf

    seen = []

    def fake(source):
        seen.append(source)
        return CompiledPdf(pdf=b"%PDF-1.5 fake", pages=1, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", fake)
    job_id, first, _ = two_versions

    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf?fit=false&version={first['id']}", headers=SESSION)

    assert response.status_code == 200
    assert "Alpha award" in seen[0] and "Beta award" not in seen[0]


def test_the_download_of_an_unknown_version_is_404(client, two_versions):
    job_id, _, _ = two_versions

    assert client.get(f"/api/jobs/{job_id}/tailoring/latex?version=nope", headers=SESSION).status_code == 404
    assert client.get(f"/api/jobs/{job_id}/tailoring/pdf?version=nope", headers=SESSION).status_code == 404
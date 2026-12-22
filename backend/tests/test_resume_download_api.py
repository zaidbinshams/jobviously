"""Tests for the LaTeX and PDF download endpoints. The compiler is replaced, so no LaTeX is needed."""

import pytest
from latex_samples import PROFILE, RESUME

from app.schemas.tailoring import TailoredResume
from app.services import latex_compile, tailoring_store
from app.services.latex_compile import CompiledPdf, LatexError

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}
DESCRIPTION = "Requirements:\n- Python and FastAPI\n- Docker, Kubernetes\n"


def setup_job(client, headers=SESSION, with_result=True):
    client.put("/api/profile", json=PROFILE, headers=headers)
    job_id = client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=headers).json()["id"]
    if with_result:
        from app.deps import get_conn
        from app.main import app

        connections = app.dependency_overrides[get_conn]()
        conn = next(connections)
        tailoring_store.save(conn, job_id, TailoredResume.model_validate(RESUME))
        connections.close()
    return job_id


@pytest.fixture
def fake_compile(monkeypatch):
    seen = []

    def fake(source):
        seen.append(source)
        return CompiledPdf(pdf=b"%PDF-1.5 fake", pages=2, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", fake)
    return seen


def test_the_latex_source_downloads_as_a_file(client):
    job_id = setup_job(client)

    response = client.get(f"/api/jobs/{job_id}/tailoring/latex", headers=SESSION)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-tex")
    assert response.headers["content-disposition"] == 'attachment; filename="Jane Q Doe resume.tex"'
    assert r"\documentclass" in response.text and r"Software Intern" in response.text


def test_the_pdf_downloads_with_its_page_count(client, fake_compile):
    job_id = setup_job(client)

    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf", headers=SESSION)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["x-page-count"] == "2"
    assert response.headers["content-disposition"] == 'attachment; filename="Jane Q Doe resume.pdf"'
    assert response.content == b"%PDF-1.5 fake"
    assert r"\documentclass" in fake_compile[0]


def test_a_compile_failure_is_reported_with_its_reason(client, monkeypatch):
    job_id = setup_job(client)

    def broken(source):
        raise LatexError("The LaTeX compiler could not build the PDF: Undefined control sequence.")

    monkeypatch.setattr(latex_compile, "compile_pdf", broken)
    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf", headers=SESSION)

    assert response.status_code == 422
    assert "Undefined control sequence" in response.json()["detail"]


def test_a_server_without_latex_says_so(client, monkeypatch):
    job_id = setup_job(client)
    monkeypatch.setattr(latex_compile, "find_engine", lambda: None)

    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf", headers=SESSION)

    assert response.status_code == 503
    assert "Tectonic" in response.json()["detail"]


def test_downloads_need_a_tailored_resume(client, fake_compile):
    job_id = setup_job(client, with_result=False)

    for kind in ("latex", "pdf"):
        response = client.get(f"/api/jobs/{job_id}/tailoring/{kind}", headers=SESSION)
        assert response.status_code == 404
    assert fake_compile == []


def test_downloads_need_a_saved_profile(client, fake_compile):
    job_id = client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=SESSION).json()["id"]

    assert client.get(f"/api/jobs/{job_id}/tailoring/pdf", headers=SESSION).status_code == 409


def test_another_session_cannot_download_my_resume(client, fake_compile):
    job_id = setup_job(client)
    client.put("/api/profile", json=PROFILE, headers=OTHER_SESSION)

    for kind in ("latex", "pdf"):
        assert client.get(f"/api/jobs/{job_id}/tailoring/{kind}", headers=OTHER_SESSION).status_code == 404
    assert fake_compile == []


def test_the_page_count_header_is_readable_from_the_browser(client):
    response = client.options(
        "/api/jobs/anything/tailoring/pdf",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    simple = client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert "X-Page-Count" in simple.headers.get("access-control-expose-headers", "")
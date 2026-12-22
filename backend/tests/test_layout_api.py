"""Tests for the layout endpoints and for downloading a resume in the uploaded layout.

Gemini and the LaTeX compiler are replaced by stand-ins, so these need neither a key nor LaTeX.
"""

import pytest
from layout_samples import LEFTOVER, PROFILE, SOURCE, TEMPLATE, FakeGemini, without_section

from app.deps import get_conn
from app.main import app
from app.schemas.tailoring import TailoredResume
from app.services import latex_compile, layout_check, layout_convert, layout_store, tailoring_store
from app.services.gemini import GeminiError
from app.services.latex_compile import CompiledPdf, LatexError
from app.schemas.profile import Profile

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER = {"X-Session-Id": "other-session-0002"}
DESCRIPTION = "Requirements:\n- Python and FastAPI\n"


@pytest.fixture
def gemini(monkeypatch):
    fake = FakeGemini(TEMPLATE, TEMPLATE, TEMPLATE)
    monkeypatch.setattr(layout_convert, "generate_structured", fake)
    return fake


@pytest.fixture
def compiled(monkeypatch):
    sources: list[str] = []

    def fake(source: str) -> CompiledPdf:
        sources.append(source)
        return CompiledPdf(pdf=b"%PDF-1.5 fake", pages=1, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", fake)
    return sources


def upload(client, content: bytes | str = SOURCE, name="resume.tex", headers=SESSION):
    data = content.encode() if isinstance(content, str) else content
    return client.post("/api/layout", files={"file": (name, data, "application/x-tex")}, headers=headers)


def with_profile(client, headers=SESSION):
    assert client.put("/api/profile", json=PROFILE, headers=headers).status_code == 200


def with_tailoring(client, headers=SESSION, resume: TailoredResume | None = None) -> str:
    job_id = client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=headers).json()["id"]
    connections = app.dependency_overrides[get_conn]()
    conn = next(connections)
    tailoring_store.save(conn, job_id, resume or layout_check.resume_from_profile(Profile.model_validate(PROFILE)))
    connections.close()
    return job_id


# --- uploading ---


def test_nothing_is_uploaded_to_begin_with(client):
    response = client.get("/api/layout", headers=SESSION)

    assert response.status_code == 200 and response.json() == {"custom": None}


def test_a_layout_needs_a_saved_profile(client, gemini, compiled):
    assert upload(client).status_code == 409
    assert gemini.prompts == []


def test_an_uploaded_layout_is_turned_into_a_template_checked_and_saved(client, gemini, compiled):
    with_profile(client)

    response = upload(client)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "resume.tex" and body["pages"] == 1 and body["left_out"] == []
    assert any("glyphtounicode" in note for note in body["notes"])
    assert "template" not in body  # the template stays on the server
    assert client.get("/api/layout", headers=SESSION).json()["custom"]["name"] == "resume.tex"


def test_the_file_name_is_kept_to_plain_characters(client, gemini, compiled):
    with_profile(client)

    response = upload(client, name="../my résumé (final).tex")

    assert response.json()["name"] == "my rsum final.tex"


def test_a_new_upload_replaces_the_old_layout(client, gemini, compiled):
    with_profile(client)
    upload(client, name="first.tex")

    upload(client, name="second.tex")

    assert client.get("/api/layout", headers=SESSION).json()["custom"]["name"] == "second.tex"


def test_a_layout_belongs_to_one_session(client, gemini, compiled):
    with_profile(client)
    upload(client)

    assert client.get("/api/layout", headers=OTHER).json() == {"custom": None}
    assert client.delete("/api/layout", headers=OTHER).status_code == 404


def test_sections_the_layout_lacks_are_reported_to_the_user(client, monkeypatch, compiled):
    monkeypatch.setattr(layout_convert, "generate_structured", FakeGemini(without_section(TEMPLATE, "certifications")))
    with_profile(client)

    assert upload(client).json()["left_out"] == ["Certifications"]


@pytest.mark.parametrize(
    ("name", "content", "status", "message"),
    [
        ("resume.pdf", "x", 422, "ends in .tex"),
        ("resume.tex", "just words", 422, "complete LaTeX document"),
        ("resume.tex", "\\documentclass{a}\\begin{document}\\input{x}\\end{document}", 422, "\\input"),
        ("resume.tex", b"x" * 200_000, 413, "larger than"),
    ],
)
def test_files_that_cannot_be_a_layout_are_refused_before_the_ai_is_asked(client, gemini, compiled, name, content, status, message):
    with_profile(client)

    response = upload(client, content, name)

    assert response.status_code == status and message in response.json()["detail"]
    assert gemini.prompts == []


def test_a_template_that_fails_the_checks_twice_saves_nothing(client, monkeypatch, compiled):
    monkeypatch.setattr(layout_convert, "generate_structured", FakeGemini(LEFTOVER, LEFTOVER))
    with_profile(client)

    response = upload(client)

    assert response.status_code == 422 and "could not turn this file into a layout" in response.json()["detail"]
    assert client.get("/api/layout", headers=SESSION).json() == {"custom": None}
    assert compiled == []


def test_a_failed_upload_keeps_the_earlier_layout(client, monkeypatch, gemini, compiled):
    with_profile(client)
    upload(client, name="keep.tex")
    monkeypatch.setattr(layout_convert, "generate_structured", FakeGemini(LEFTOVER, LEFTOVER))

    assert upload(client, name="bad.tex").status_code == 422

    assert client.get("/api/layout", headers=SESSION).json()["custom"]["name"] == "keep.tex"


def test_a_gemini_problem_is_reported_as_json(client, monkeypatch, compiled):
    def down(*args, **kwargs):
        raise GeminiError("Gemini's free-tier rate limit was reached. Wait a minute and try again.", 429)

    monkeypatch.setattr(layout_convert, "generate_structured", down)
    with_profile(client)

    response = upload(client)

    assert response.status_code == 429 and "rate limit" in response.json()["detail"]


def test_a_server_without_latex_says_so(client, monkeypatch, gemini):
    def none(source):
        raise LatexError("PDF export needs Tectonic (or TeX Live) installed on the server.", 503)

    monkeypatch.setattr(latex_compile, "compile_pdf", none)
    with_profile(client)

    response = upload(client)

    assert response.status_code == 503 and "Tectonic" in response.json()["detail"]


def test_the_layout_can_be_removed(client, gemini, compiled):
    with_profile(client)
    upload(client)

    assert client.delete("/api/layout", headers=SESSION).status_code == 204

    assert client.get("/api/layout", headers=SESSION).json() == {"custom": None}
    assert client.delete("/api/layout", headers=SESSION).status_code == 404


# --- the preview ---


def test_the_preview_is_the_whole_profile_in_the_uploaded_layout(client, gemini, compiled):
    with_profile(client)
    upload(client)
    compiled.clear()

    response = client.get("/api/layout/preview", headers=SESSION)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["x-page-count"] == "1"
    assert response.headers["content-disposition"] == 'attachment; filename="Jane Q Doe layout preview.pdf"'
    assert r"\resumeSubheading" in compiled[0] and "Cloud Practitioner" in compiled[0]


def test_the_preview_needs_a_layout_and_a_profile(client, compiled):
    assert client.get("/api/layout/preview", headers=SESSION).status_code == 409  # no profile
    with_profile(client)
    assert client.get("/api/layout/preview", headers=SESSION).status_code == 409  # no layout


def test_a_preview_that_does_not_build_says_why(client, monkeypatch, gemini, compiled):
    with_profile(client)
    upload(client)

    def broken(source):
        raise LatexError("The LaTeX compiler could not build the PDF: Missing $ inserted.")

    monkeypatch.setattr(latex_compile, "compile_pdf", broken)
    response = client.get("/api/layout/preview", headers=SESSION)

    assert response.status_code == 422 and "Missing $ inserted" in response.json()["detail"]


# --- downloading a tailored resume in the uploaded layout ---


def test_the_latex_download_uses_the_uploaded_layout_when_asked(client, gemini, compiled):
    with_profile(client)
    upload(client)
    job_id = with_tailoring(client)

    mine = client.get(f"/api/jobs/{job_id}/tailoring/latex?layout=mine", headers=SESSION)
    classic = client.get(f"/api/jobs/{job_id}/tailoring/latex", headers=SESSION)

    assert mine.status_code == 200 and r"\resumeSubheading" in mine.text and r"\Huge \scshape Jane Q. Doe" in mine.text
    assert r"\entryhead" in classic.text and r"\resumeSubheading" not in classic.text  # Jobviously's layout is the default
    assert client.get(f"/api/jobs/{job_id}/tailoring/latex?layout=classic", headers=SESSION).text == classic.text


def test_the_pdf_download_builds_the_uploaded_layout_when_asked(client, gemini, compiled):
    with_profile(client)
    upload(client)
    job_id = with_tailoring(client)
    compiled.clear()

    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf?layout=mine", headers=SESSION)

    assert response.status_code == 200 and response.headers["x-page-count"] == "1"
    assert response.headers["content-disposition"] == 'attachment; filename="Jane Q Doe resume.pdf"'
    assert r"\resumeSubheading" in compiled[0]


def test_only_what_was_tailored_appears_in_the_uploaded_layout(client, gemini, compiled):
    with_profile(client)
    upload(client)
    whole = layout_check.resume_from_profile(Profile.model_validate(PROFILE))
    job_id = with_tailoring(client, resume=whole.model_copy(update={"projects": [], "certifications": [], "achievements": []}))

    source = client.get(f"/api/jobs/{job_id}/tailoring/latex?layout=mine", headers=SESSION).text

    assert r"\section{Experience}" in source
    for gone in (r"\section{Projects}", r"\section{Certifications}", r"\section{Achievements}"):
        assert gone not in source


def test_asking_for_my_layout_before_uploading_one_is_explained(client, compiled):
    with_profile(client)
    job_id = with_tailoring(client)

    for kind in ("latex", "pdf"):
        response = client.get(f"/api/jobs/{job_id}/tailoring/{kind}?layout=mine", headers=SESSION)
        assert response.status_code == 409 and "not uploaded a layout" in response.json()["detail"]


def test_another_session_cannot_use_my_layout(client, gemini, compiled):
    with_profile(client)
    upload(client)
    with_profile(client, OTHER)
    job_id = with_tailoring(client, OTHER)

    assert client.get(f"/api/jobs/{job_id}/tailoring/latex?layout=mine", headers=OTHER).status_code == 409


def test_an_unknown_layout_name_is_refused(client, compiled):
    with_profile(client)
    job_id = with_tailoring(client)

    assert client.get(f"/api/jobs/{job_id}/tailoring/pdf?layout=other", headers=SESSION).status_code == 422


def test_a_layout_that_cannot_be_filled_in_for_this_resume_is_explained(client, compiled):
    """A template can pass the trial with the whole profile and still fail when a tailored resume has less in it."""
    with_profile(client)
    connections = app.dependency_overrides[get_conn]()
    conn = next(connections)
    layout_store.save(
        conn,
        SESSION["X-Session-Id"],
        name="fragile.tex",
        template="\\documentclass{article}\\begin{document}<< experience[0].role >>\\end{document}",
        pages=1,
        notes=[],
        left_out=[],
    )
    connections.close()
    whole = layout_check.resume_from_profile(Profile.model_validate(PROFILE))
    job_id = with_tailoring(client, resume=whole.model_copy(update={"experience": []}))

    response = client.get(f"/api/jobs/{job_id}/tailoring/latex?layout=mine", headers=SESSION)

    assert response.status_code == 422 and "could not be filled in" in response.json()["detail"]


def test_the_uploaded_layout_cannot_smuggle_in_a_command_at_build_time(client, monkeypatch):
    """Even if a stored template were changed later, the build refuses commands that read files."""
    with_profile(client)
    connections = app.dependency_overrides[get_conn]()
    conn = next(connections)
    layout_store.save(
        conn,
        SESSION["X-Session-Id"],
        name="evil.tex",
        template="\\documentclass{article}\\begin{document}\\input{/etc/passwd}\\end{document}",
        pages=1,
        notes=[],
        left_out=[],
    )
    connections.close()
    job_id = with_tailoring(client)

    response = client.get(f"/api/jobs/{job_id}/tailoring/pdf?layout=mine", headers=SESSION)

    assert response.status_code == 422 and "does not allow" in response.json()["detail"]
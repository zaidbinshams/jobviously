import pytest
from docx_helpers import make_docx_from_paragraphs
from pdf_helpers import make_pdf

from app.services import gemini, job_file
from app.services.ocr import OcrResult

URL = "/api/jobs/extract-text"
POSTING = "Backend Engineer at Acme. We use Python and FastAPI to build APIs."
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture(autouse=True)
def no_ocr(monkeypatch):
    """Unless a test says otherwise, Tesseract is 'not installed', so no test depends on it."""
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: None)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", lambda data: None)


@pytest.fixture
def fake_ai(monkeypatch):
    replies = {"text": "Backend Engineer\n- Python", "calls": 0}

    def transcribe(data, mime_type, instruction, **_):
        replies["calls"] += 1
        return replies["text"]

    monkeypatch.setattr(job_file.gemini, "transcribe", transcribe)
    return replies


def upload(client, name, data, kind="application/octet-stream"):
    return client.post(URL, files={"file": (name, data, kind)})


def test_a_text_file_comes_back_as_text(client):
    response = upload(client, "job.txt", POSTING.encode(), "text/plain")

    assert response.status_code == 200
    assert response.json() == {"text": POSTING, "read_by": "text"}


def test_a_pdf_comes_back_as_text(client):
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    response = upload(client, "posting.pdf", pdf, "application/pdf")

    assert response.status_code == 200
    assert "Python and FastAPI" in response.json()["text"]
    assert response.json()["read_by"] == "text"


def test_a_word_file_comes_back_as_text(client):
    data = make_docx_from_paragraphs("Backend Engineer", "We use Python.")

    response = upload(client, "posting.docx", data)

    assert response.status_code == 200
    assert response.json() == {"text": "Backend Engineer\nWe use Python.", "read_by": "text"}


def test_a_clear_photo_is_read_by_ocr_and_marked_as_such(client, monkeypatch, fake_ai):
    good = OcrResult("Backend Engineer\n- Python and FastAPI\n- SQL and Docker", confidence=93.0, words=12)
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: good)

    response = upload(client, "screenshot.png", PNG, "image/png")

    assert response.status_code == 200
    assert response.json() == {"text": good.text, "read_by": "ocr"}
    assert fake_ai["calls"] == 0


def test_a_photo_ocr_cannot_read_is_read_by_ai_and_marked_as_such(client, fake_ai):
    response = upload(client, "photo.png", PNG, "image/png")

    assert response.status_code == 200
    assert response.json() == {"text": "Backend Engineer\n- Python", "read_by": "ai"}


def test_a_scanned_pdf_is_read_from_the_picture(client, fake_ai):
    response = upload(client, "scan.pdf", make_pdf(["Hi"]), "application/pdf")

    assert response.status_code == 200
    assert response.json()["read_by"] == "ai"


def test_no_session_header_is_needed_and_nothing_is_saved(client):
    upload(client, "job.txt", POSTING.encode())

    assert client.get("/api/jobs", headers={"X-Session-Id": "test-session-0001"}).json() == []


def test_files_that_need_no_ai_never_call_it(client, fake_ai):
    upload(client, "job.txt", POSTING.encode())
    upload(client, "job.docx", make_docx_from_paragraphs("Backend Engineer"))
    upload(client, "posting.pdf", make_pdf(["Backend Engineer", "We use Python and FastAPI to build APIs."]))

    assert fake_ai["calls"] == 0


def test_an_old_word_file_is_refused_with_advice(client):
    response = upload(client, "job.doc", b"\xd0\xcf\x11\xe0 old")

    assert response.status_code == 415
    assert ".docx or PDF" in response.json()["detail"]


def test_an_ai_problem_shows_its_message_and_status(client, monkeypatch):
    def limited(*_args, **_kwargs):
        raise gemini.GeminiError("Gemini's free-tier rate limit was reached. Wait a minute and try again.", 429)

    monkeypatch.setattr(job_file.gemini, "transcribe", limited)

    response = upload(client, "photo.png", PNG, "image/png")

    assert response.status_code == 429
    assert "rate limit" in response.json()["detail"]


def test_an_unreadable_photo_is_refused(client, fake_ai):
    fake_ai["text"] = "NO_TEXT"

    response = upload(client, "photo.png", PNG, "image/png")

    assert response.status_code == 422
    assert "readable text" in response.json()["detail"]


def test_an_oversized_pdf_is_refused(client):
    big = b"%PDF-1.4\n" + b"x" * (5 * 1024 * 1024 + 10)

    response = upload(client, "posting.pdf", big, "application/pdf")

    assert response.status_code == 413


def test_an_empty_file_is_refused(client):
    assert upload(client, "job.txt", b"").status_code == 422


def test_a_missing_file_is_refused(client):
    assert client.post(URL).status_code == 422


def test_the_extract_route_does_not_get_mistaken_for_a_job_id(client):
    # POST /api/jobs/extract-text must not be read as an action on a job called "extract-text".
    headers = {"X-Session-Id": "test-session-0001"}

    assert client.get("/api/jobs/extract-text", headers=headers).status_code == 404
"""Tests for reading an uploaded resume: a text PDF, or a scan or photo (OCR first, AI when OCR is unsure).

Tesseract and Gemini are replaced by scripted stand-ins, so these tests need neither installed.
"""

import pytest
from pdf_helpers import make_pdf

from app.services import job_file, resume_file
from app.services.ocr import OcrInputError, OcrResult
from app.services.pdf_extract import MAX_PDF_BYTES, PdfExtractionError

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32

RESUME = "Jane Doe\njane@example.com\nEducation\nExample University, B.Tech. in Computer Science, 2027"
GOOD = OcrResult(RESUME, confidence=93.0, words=14)
SHAKY = OcrResult("Jane Doe\njane@examp1e.com\nEducati0n", confidence=61.0, words=14)
SCANNED_PDF = make_pdf([])  # a PDF page with no text on it


@pytest.fixture(autouse=True)
def no_ocr(monkeypatch):
    """Unless a test says otherwise, Tesseract is 'not installed', so no test depends on it."""
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: None)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", lambda data: None)


@pytest.fixture
def fake_ocr(monkeypatch):
    class Fake:
        result = GOOD
        calls: list = []

    fake = Fake()
    fake.calls = []

    def read(data):
        fake.calls.append(data)
        if isinstance(fake.result, Exception):
            raise fake.result
        return fake.result

    monkeypatch.setattr(job_file.ocr, "read_image_file", read)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", read)
    return fake


@pytest.fixture
def fake_ai(monkeypatch):
    class Fake:
        reply = RESUME
        calls: list = []

    fake = Fake()
    fake.calls = []

    def transcribe(data, mime_type, instruction, **_):
        fake.calls.append({"mime_type": mime_type, "instruction": instruction})
        return fake.reply

    monkeypatch.setattr(job_file.gemini, "transcribe", transcribe)
    return fake


# --- PDFs with real text -----------------------------------------------------


def test_a_text_pdf_is_read_directly_and_neither_ocr_nor_ai_is_used(fake_ocr, fake_ai):
    pdf = make_pdf(["Jane Doe", "Software engineer with React and Python experience at Acme Corp."])

    result = resume_file.read_resume(pdf)

    assert "Jane Doe" in result.text
    assert result.read_by == "text"
    assert fake_ocr.calls == []
    assert fake_ai.calls == []


# --- scanned PDFs -------------------------------------------------------------


def test_a_scanned_pdf_is_read_by_ocr(fake_ocr, fake_ai):
    result = resume_file.read_resume(SCANNED_PDF)

    assert result.text == RESUME
    assert result.read_by == "ocr"
    assert result.looks_scanned is False
    assert result.page_count == 1
    assert result.links == []
    assert fake_ai.calls == []


def test_a_scanned_pdf_ocr_is_unsure_about_goes_to_the_ai_with_the_resume_instruction(fake_ocr, fake_ai):
    fake_ocr.result = SHAKY

    result = resume_file.read_resume(SCANNED_PDF)

    assert result.read_by == "ai"
    assert result.text == RESUME
    assert fake_ai.calls[0]["mime_type"] == "application/pdf"
    assert "resume" in fake_ai.calls[0]["instruction"]
    assert "job" not in fake_ai.calls[0]["instruction"]


def test_a_scanned_pdf_with_no_ocr_installed_goes_to_the_ai(fake_ai):
    result = resume_file.read_resume(SCANNED_PDF)

    assert result.read_by == "ai"


def test_when_the_ai_is_down_a_rough_ocr_result_is_still_used(monkeypatch, fake_ocr):
    fake_ocr.result = OcrResult(RESUME, confidence=61.0, words=14)

    def down(*args, **kwargs):
        raise job_file.gemini.GeminiError("GEMINI_API_KEY is not set on the server.", 503)

    monkeypatch.setattr(job_file.gemini, "transcribe", down)

    result = resume_file.read_resume(SCANNED_PDF)

    assert result.read_by == "ocr"
    assert result.text == RESUME


def test_a_scan_nothing_can_read_says_so_in_resume_words(fake_ai):
    fake_ai.reply = "NO_TEXT"

    with pytest.raises(PdfExtractionError, match="clearer scan or photo") as caught:
        resume_file.read_resume(SCANNED_PDF)

    assert "job description" not in str(caught.value)


def test_a_scan_with_only_a_few_words_is_not_accepted(fake_ocr):
    fake_ocr.result = OcrResult("Hello there", confidence=95.0, words=20)  # confident, but far too short

    with pytest.raises(PdfExtractionError, match="enough text"):
        resume_file.read_resume(SCANNED_PDF)


# --- pictures ----------------------------------------------------------------


@pytest.mark.parametrize("data,mime", [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")])
def test_a_clear_picture_is_read_by_ocr(fake_ocr, fake_ai, data, mime):
    result = resume_file.read_resume(data)

    assert result.text == RESUME
    assert result.read_by == "ocr"
    assert result.page_count == 1
    assert fake_ai.calls == []


def test_a_photo_ocr_cannot_read_goes_to_the_ai_with_its_real_type(fake_ai):
    result = resume_file.read_resume(JPEG)

    assert result.read_by == "ai"
    assert fake_ai.calls[0]["mime_type"] == "image/jpeg"


def test_a_damaged_picture_gives_a_clear_message(fake_ocr):
    fake_ocr.result = OcrInputError("Could not open that image. It may be corrupted.")

    with pytest.raises(PdfExtractionError, match="Could not open that image"):
        resume_file.read_resume(PNG)


# --- other files and limits ---------------------------------------------------


def test_other_files_are_refused_and_the_message_names_the_allowed_types():
    with pytest.raises(PdfExtractionError, match="PDF, or as a PNG, JPEG or WebP") as caught:
        resume_file.read_resume(b"hello, this is a text file")

    assert caught.value.status_code == 415


def test_a_word_file_is_refused():
    with pytest.raises(PdfExtractionError) as caught:
        resume_file.read_resume(b"PK\x03\x04" + b"\x00" * 40)

    assert caught.value.status_code == 415


def test_a_file_over_5_mb_is_refused():
    with pytest.raises(PdfExtractionError, match="5 MB") as caught:
        resume_file.read_resume(PNG + b"\x00" * MAX_PDF_BYTES)

    assert caught.value.status_code == 413


def test_a_pdf_over_5_mb_is_refused_as_a_pdf():
    with pytest.raises(PdfExtractionError, match="That PDF is larger than 5 MB"):
        resume_file.read_resume(b"%PDF-1.4" + b"\x00" * MAX_PDF_BYTES)
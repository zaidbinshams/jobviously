import io
import zipfile

import pytest
from docx_helpers import NAMESPACES, make_docx, make_docx_from_paragraphs, paragraph
from pdf_helpers import make_pdf

from app.services import job_file
from app.services.job_file import JobFileError, extract_job_text
from app.services.ocr import OcrInputError, OcrResult

POSTING = "Backend Engineer at Acme. We use Python and FastAPI to build APIs."
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 32


def text_of(filename, data):
    return extract_job_text(filename, data).text


GOOD = OcrResult("Backend Engineer\n- Python and FastAPI\n- SQL and Docker", confidence=93.0, words=12)
SHAKY = OcrResult("Backend Enginecr\n- Pyth0n", confidence=61.0, words=12)


@pytest.fixture(autouse=True)
def no_ocr(monkeypatch):
    """Unless a test says otherwise, Tesseract is 'not installed', so no test depends on it."""
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: None)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", lambda data: None)


@pytest.fixture
def fake_ocr(monkeypatch):
    """Stands in for Tesseract: records what it was given and answers with a scripted result."""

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
    """Stands in for Gemini: records what it was asked and answers with a scripted reply."""

    class Fake:
        reply = "Backend Engineer\n- Python"
        calls: list = []

    fake = Fake()
    fake.calls = []

    def transcribe(data, mime_type, instruction, **_):
        fake.calls.append({"data": data, "mime_type": mime_type, "instruction": instruction})
        return fake.reply

    monkeypatch.setattr(job_file.gemini, "transcribe", transcribe)
    return fake


# --- text files -------------------------------------------------------------


def test_reads_a_utf8_text_file():
    assert text_of("job.txt", POSTING.encode()) == POSTING


def test_a_byte_order_mark_is_not_part_of_the_text():
    assert text_of("job.txt", b"\xef\xbb\xbf" + POSTING.encode()) == POSTING


def test_reads_a_windows_text_file_with_smart_quotes():
    data = "You’ll work with Python – and Go.".encode("cp1252")

    assert text_of("job.txt", data) == "You’ll work with Python – and Go."


def test_tidies_line_endings_and_blank_lines():
    data = b"About the role  \r\n\r\n\r\n\r\nRequirements:\r\n- Python\r\n"

    assert text_of("job.txt", data) == "About the role\n\nRequirements:\n- Python"


def test_markdown_files_are_read_as_text():
    assert text_of("posting.md", b"# Backend Engineer\n- Python") == "# Backend Engineer\n- Python"


def test_the_extension_is_not_case_sensitive():
    assert text_of("JOB.TXT", POSTING.encode()) == POSTING


def test_a_text_file_is_marked_as_plain_text():
    assert extract_job_text("job.txt", POSTING.encode()).read_by == "text"


def test_an_empty_text_file_is_rejected():
    with pytest.raises(JobFileError, match="empty"):
        text_of("job.txt", b"  \n \n")


def test_a_binary_file_named_txt_is_rejected():
    with pytest.raises(JobFileError, match="does not look like a text file") as error:
        text_of("job.txt", b"\x01\x02\x00\x00binary")
    assert error.value.status_code == 415


def test_a_huge_text_file_is_rejected():
    with pytest.raises(JobFileError, match="1 MB") as error:
        text_of("job.txt", b"x" * (1024 * 1024 + 1))
    assert error.value.status_code == 413


# --- Word files -------------------------------------------------------------


def test_reads_a_docx():
    data = make_docx_from_paragraphs("Backend Engineer", "", "", "We use Python and FastAPI.")

    assert text_of("posting.docx", data) == "Backend Engineer\n\nWe use Python and FastAPI."


def test_a_docx_keeps_bullets_tabs_and_line_breaks():
    body = (
        paragraph("Requirements:")
        + paragraph("Python", bullet=True)
        + paragraph("SQL", bullet=True)
        + paragraph("Salary\tCompetitive")
        + paragraph("Line one\nLine two")
    )

    assert text_of("job.docx", make_docx(body)) == (
        "Requirements:\n- Python\n- SQL\nSalary\tCompetitive\nLine one\nLine two"
    )


def test_a_docx_reads_bullets_made_with_a_list_style():
    # Word's "List Bullet" and "List Paragraph" styles carry the bullet in the style, not the paragraph.
    body = (
        paragraph("Requirements", style="Heading1")
        + paragraph("Python", style="ListBullet")
        + paragraph("SQL", style="ListParagraph")
    )

    assert text_of("job.docx", make_docx(body)) == "Requirements\n- Python\n- SQL"


def test_a_docx_reads_text_inside_tables():
    table = f"<w:tbl><w:tr><w:tc>{paragraph('Location')}</w:tc><w:tc>{paragraph('Remote')}</w:tc></w:tr></w:tbl>"

    assert text_of("job.docx", make_docx(paragraph("About") + table)) == "About\nLocation\nRemote"


def test_a_docx_does_not_repeat_text_that_word_stores_twice():
    # Word saves a text box twice: once normally and once as a "fallback" for old readers.
    box = (
        '<w:p><w:r><mc:AlternateContent><mc:Choice><w:txbxContent>'
        + paragraph("Apply by Friday")
        + "</w:txbxContent></mc:Choice><mc:Fallback><w:txbxContent>"
        + paragraph("Apply by Friday")
        + "</w:txbxContent></mc:Fallback></mc:AlternateContent></w:r></w:p>"
    )

    assert text_of("job.docx", make_docx(paragraph("Intro") + box)).count("Apply by Friday") == 1


def test_a_docx_is_recognised_by_its_content_not_its_name():
    assert text_of("posting.bin", make_docx_from_paragraphs("Backend Engineer")) == "Backend Engineer"


def test_a_docx_with_no_text_is_rejected():
    with pytest.raises(JobFileError, match="no text"):
        text_of("job.docx", make_docx(paragraph("  ")))


def test_a_broken_docx_is_rejected():
    for data in (b"not a zip at all", b"PK\x03\x04 truncated"):
        with pytest.raises(JobFileError, match="Could not read this Word file"):
            text_of("job.docx", data)


def test_a_zip_that_is_not_a_word_file_is_rejected():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")

    with pytest.raises(JobFileError, match="Could not read this Word file"):
        text_of("job.docx", out.getvalue())


def test_a_zip_bomb_is_refused_before_it_is_unpacked(monkeypatch):
    monkeypatch.setattr(job_file, "MAX_DOCX_XML_BYTES", 100)
    data = make_docx_from_paragraphs("x" * 500)

    with pytest.raises(JobFileError, match="too large") as error:
        text_of("job.docx", data)
    assert error.value.status_code == 413


def test_a_huge_word_file_is_refused():
    with pytest.raises(JobFileError, match="5 MB") as error:
        text_of("job.docx", b"x" * (5 * 1024 * 1024 + 1))
    assert error.value.status_code == 413


def test_the_xml_of_a_docx_cannot_expand_without_limit():
    # An "entity bomb": a tiny file whose XML would expand to gigabytes if it were allowed to.
    bomb = (
        '<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">'
        + "".join(f'<!ENTITY b{i} "&{"a" if i == 0 else f"b{i - 1}"};&{"a" if i == 0 else f"b{i - 1}"};">' for i in range(30))
        + f"]><w:document {NAMESPACES}><w:body><w:p><w:r><w:t>&b29;</w:t></w:r></w:p></w:body></w:document>"
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("word/document.xml", bomb)

    with pytest.raises(JobFileError, match="Could not read this Word file"):
        text_of("job.docx", out.getvalue())


# --- other kinds of file ----------------------------------------------------


@pytest.mark.parametrize("name", ["job.doc", "job.DOC", "job.rtf", "job.odt"])
def test_old_word_processor_files_get_a_specific_message(name):
    with pytest.raises(JobFileError, match=r"\.docx or PDF") as error:
        text_of(name, b"\xd0\xcf\x11\xe0 old word file")
    assert error.value.status_code == 415


@pytest.mark.parametrize("name", ["job", "job.html", "job.xlsx"])
def test_unknown_kinds_of_file_are_rejected(name):
    with pytest.raises(JobFileError, match="Upload a PDF, Word") as error:
        text_of(name, POSTING.encode())
    assert error.value.status_code == 415


# --- PDFs -------------------------------------------------------------------


def test_reads_a_pdf():
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    text = text_of("posting.pdf", pdf)

    assert "Backend Engineer" in text
    assert "Python and FastAPI" in text


def test_a_pdf_with_real_text_does_not_use_ai(fake_ai):
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    result = extract_job_text("posting.pdf", pdf)

    assert result.read_by == "text"
    assert fake_ai.calls == []


def test_a_pdf_is_recognised_by_its_content_not_its_name():
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    assert "Backend Engineer" in text_of("posting.txt", pdf)


def test_a_broken_pdf_is_rejected():
    with pytest.raises(JobFileError, match="Could not read this PDF"):
        text_of("posting.pdf", b"%PDF-1.4 this is not really a pdf")


# --- scans and photos -------------------------------------------------------


def test_a_clear_photo_is_read_by_ocr_without_asking_the_ai(fake_ocr, fake_ai):
    result = extract_job_text("screenshot.png", PNG)

    assert result.text == GOOD.text
    assert result.read_by == "ocr"
    assert fake_ai.calls == []


def test_a_scanned_pdf_is_read_by_ocr(fake_ocr, fake_ai):
    scan = make_pdf(["Hi"])  # almost no text: looks like a scan

    result = extract_job_text("scan.pdf", scan)

    assert result.read_by == "ocr"
    assert fake_ocr.calls == [scan]
    assert fake_ai.calls == []


def test_a_photo_ocr_is_unsure_about_goes_to_the_ai(fake_ocr, fake_ai):
    fake_ocr.result = SHAKY

    result = extract_job_text("photo.jpg", JPEG)

    assert result.text == "Backend Engineer\n- Python"
    assert result.read_by == "ai"
    assert len(fake_ai.calls) == 1


def test_a_picture_with_no_words_for_ocr_goes_to_the_ai(fake_ocr, fake_ai):
    fake_ocr.result = OcrResult("", confidence=0.0, words=0)

    assert extract_job_text("photo.jpg", JPEG).read_by == "ai"


def test_without_tesseract_the_ai_reads_the_picture(fake_ai):
    # The no_ocr fixture makes read_image_file return None, as when Tesseract is not installed.
    assert extract_job_text("photo.png", PNG).read_by == "ai"
    assert len(fake_ai.calls) == 1


def test_a_scanned_pdf_goes_to_the_ai_as_a_pdf(fake_ocr, fake_ai):
    fake_ocr.result = SHAKY
    scan = make_pdf(["Hi"])

    extract_job_text("scan.pdf", scan)

    assert fake_ai.calls[0]["mime_type"] == "application/pdf"
    assert fake_ai.calls[0]["data"] == scan


@pytest.mark.parametrize(
    ("data", "mime_type"),
    [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")],
)
def test_the_ai_is_told_what_kind_of_picture_it_is_given(fake_ai, data, mime_type):
    extract_job_text("photo.whatever", data)

    assert fake_ai.calls[0]["mime_type"] == mime_type


def test_if_the_ai_is_unavailable_the_rough_ocr_text_is_used(fake_ocr, monkeypatch):
    fake_ocr.result = SHAKY

    def down(*_args, **_kwargs):
        raise job_file.gemini.GeminiError("GEMINI_API_KEY is not set on the server.", 503)

    monkeypatch.setattr(job_file.gemini, "transcribe", down)

    result = extract_job_text("photo.jpg", JPEG)

    assert result.read_by == "ocr"
    assert result.text == SHAKY.text


def test_if_both_ocr_and_the_ai_fail_the_ai_problem_is_shown(monkeypatch):
    def down(*_args, **_kwargs):
        raise job_file.gemini.GeminiError("Gemini's free-tier rate limit was reached.", 429)

    monkeypatch.setattr(job_file.gemini, "transcribe", down)

    with pytest.raises(job_file.gemini.GeminiError, match="rate limit"):
        text_of("photo.png", PNG)


def test_a_picture_that_cannot_be_opened_is_rejected_without_asking_the_ai(fake_ocr, fake_ai):
    fake_ocr.result = OcrInputError("Could not open that image. It may be corrupted.")

    with pytest.raises(JobFileError, match="Could not open that image"):
        text_of("photo.png", PNG)
    assert fake_ai.calls == []


def test_the_ai_is_told_to_copy_the_text_and_not_to_improve_it(fake_ai):
    extract_job_text("photo.png", PNG)

    instruction = fake_ai.calls[0]["instruction"]
    assert "exactly as written" in instruction
    assert "Do not summarise, translate, correct" in instruction
    assert "[illegible]" in instruction


def test_the_ai_reply_is_tidied(fake_ai):
    fake_ai.reply = "```\nBackend Engineer  \r\n\r\n\r\n\r\n- Python\n```"

    assert text_of("photo.png", PNG) == "Backend Engineer\n\n- Python"


@pytest.mark.parametrize("reply", ["NO_TEXT", "", "  \n "])
def test_a_file_with_no_readable_text_is_rejected(fake_ai, reply):
    fake_ai.reply = reply

    with pytest.raises(JobFileError, match="Could not find any readable text"):
        text_of("photo.png", PNG)


def test_a_huge_image_is_refused_without_reading_it(fake_ocr, fake_ai):
    with pytest.raises(JobFileError, match="image is larger than 5 MB") as error:
        text_of("photo.png", PNG + b"x" * (5 * 1024 * 1024))
    assert error.value.status_code == 413
    assert fake_ocr.calls == []
    assert fake_ai.calls == []
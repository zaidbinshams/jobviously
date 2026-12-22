import pytest
from pdf_helpers import make_pdf

from app.services.job_file import JobFileError, extract_job_text

POSTING = "Backend Engineer at Acme. We use Python and FastAPI to build APIs."


# --- text files -------------------------------------------------------------


def test_reads_a_utf8_text_file():
    assert extract_job_text("job.txt", POSTING.encode()) == POSTING


def test_a_byte_order_mark_is_not_part_of_the_text():
    assert extract_job_text("job.txt", b"\xef\xbb\xbf" + POSTING.encode()) == POSTING


def test_reads_a_windows_text_file_with_smart_quotes():
    data = "You’ll work with Python – and Go.".encode("cp1252")

    assert extract_job_text("job.txt", data) == "You’ll work with Python – and Go."


def test_tidies_line_endings_and_blank_lines():
    data = b"About the role  \r\n\r\n\r\n\r\nRequirements:\r\n- Python\r\n"

    assert extract_job_text("job.txt", data) == "About the role\n\nRequirements:\n- Python"


def test_markdown_files_are_read_as_text():
    assert extract_job_text("posting.md", b"# Backend Engineer\n- Python") == "# Backend Engineer\n- Python"


def test_the_extension_is_not_case_sensitive():
    assert extract_job_text("JOB.TXT", POSTING.encode()) == POSTING


def test_an_empty_text_file_is_rejected():
    with pytest.raises(JobFileError, match="empty"):
        extract_job_text("job.txt", b"  \n \n")


def test_a_binary_file_named_txt_is_rejected():
    with pytest.raises(JobFileError, match="does not look like a text file") as error:
        extract_job_text("job.txt", b"PK\x03\x04\x00\x00binary")
    assert error.value.status_code == 415


def test_a_huge_text_file_is_rejected():
    with pytest.raises(JobFileError, match="1 MB") as error:
        extract_job_text("job.txt", b"x" * (1024 * 1024 + 1))
    assert error.value.status_code == 413


# --- other kinds of file ----------------------------------------------------


@pytest.mark.parametrize("name", ["job.docx", "job.DOC", "job.rtf", "job.odt"])
def test_word_processor_files_get_a_specific_message(name):
    with pytest.raises(JobFileError, match="Word files") as error:
        extract_job_text(name, b"PK\x03\x04 anything")
    assert error.value.status_code == 415


@pytest.mark.parametrize("name", ["job.png", "job", "job.html"])
def test_unknown_kinds_of_file_are_rejected(name):
    with pytest.raises(JobFileError, match="PDF or a plain text") as error:
        extract_job_text(name, POSTING.encode())
    assert error.value.status_code == 415


# --- PDFs -------------------------------------------------------------------


def test_reads_a_pdf():
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    text = extract_job_text("posting.pdf", pdf)

    assert "Backend Engineer" in text
    assert "Python and FastAPI" in text


def test_a_pdf_is_recognised_by_its_content_not_its_name():
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    assert "Backend Engineer" in extract_job_text("posting.txt", pdf)


def test_a_scanned_pdf_is_rejected_with_advice():
    with pytest.raises(JobFileError, match="looks scanned.*Paste"):
        extract_job_text("posting.pdf", make_pdf(["Hi"]))


def test_a_broken_pdf_is_rejected():
    with pytest.raises(JobFileError, match="Could not read this PDF"):
        extract_job_text("posting.pdf", b"%PDF-1.4 this is not really a pdf")
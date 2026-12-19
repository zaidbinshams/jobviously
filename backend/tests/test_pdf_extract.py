import pytest
from pdf_helpers import make_pdf, make_pdf_with_shift

from app.services import pdf_extract
from app.services.pdf_extract import MAX_PDF_BYTES, PdfExtractionError, extract_text


def test_extracts_text_from_pdf():
    pdf = make_pdf(["Jane Doe", "Python and FastAPI developer with API experience"])
    result = extract_text(pdf)
    assert "Jane Doe" in result.text
    assert "FastAPI" in result.text
    assert result.page_count == 1
    assert result.looks_scanned is False


def test_small_gaps_between_words_become_spaces():
    # LaTeX-style PDF: words are separated by a ~1.9 pt cursor jump, not a space.
    pdf = make_pdf_with_shift(["Hello", "World", "from", "LaTeX"], shift=-160)
    assert "Hello World from LaTeX" in extract_text(pdf).text


def test_tight_kerning_does_not_split_a_word():
    pdf = make_pdf_with_shift(["Wo", "rd", "ing"], shift=40)
    assert "Wording" in extract_text(pdf).text


def test_pdf_without_text_is_flagged_as_scanned():
    result = extract_text(make_pdf([]))
    assert result.text == ""
    assert result.looks_scanned is True


def test_non_pdf_is_rejected():
    with pytest.raises(PdfExtractionError) as exc_info:
        extract_text(b"just some text")
    assert exc_info.value.status_code == 415


def test_oversized_file_is_rejected():
    with pytest.raises(PdfExtractionError) as exc_info:
        extract_text(b"%PDF-" + b"0" * MAX_PDF_BYTES)
    assert exc_info.value.status_code == 413


def test_corrupted_pdf_is_rejected():
    with pytest.raises(PdfExtractionError) as exc_info:
        extract_text(b"%PDF-1.4 this is not really a pdf")
    assert exc_info.value.status_code == 422


def test_too_many_pages_is_rejected(monkeypatch):
    monkeypatch.setattr(pdf_extract, "MAX_PAGES", 0)
    with pytest.raises(PdfExtractionError) as exc_info:
        extract_text(make_pdf(["one page is already too many here"]))
    assert exc_info.value.status_code == 422
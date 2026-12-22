"""Tests of the Tesseract wrapper. The ones that really run Tesseract are skipped if it is not installed."""

import io

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.services import ocr
from app.services.ocr import OcrInputError, OcrResult

needs_tesseract = pytest.mark.skipif(not ocr.is_available(), reason="Tesseract is not installed")

LINES = ["Backend Engineer at Acme", "We use Python and FastAPI", "Experience with SQL and Docker"]


def picture(lines=LINES, size=(900, 300)) -> Image.Image:
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=32)
    for i, line in enumerate(lines):
        draw.text((30, 30 + i * 60), line, fill="black", font=font)
    return image


def as_png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def as_pdf(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "PDF")
    return out.getvalue()


# --- deciding whether a result is good enough --------------------------------


def test_a_confident_result_with_enough_words_is_good():
    assert OcrResult("text", confidence=90.0, words=20).is_good


def test_an_unsure_result_is_not_good():
    assert not OcrResult("text", confidence=70.0, words=20).is_good


def test_a_result_with_hardly_any_words_is_not_good():
    assert not OcrResult("text", confidence=95.0, words=3).is_good


# --- when Tesseract is missing or fails --------------------------------------


def test_nothing_is_read_when_tesseract_is_not_installed(monkeypatch):
    monkeypatch.setattr(ocr, "is_available", lambda: False)

    assert ocr.read_image_file(as_png(picture())) is None
    assert ocr.read_pdf_file(as_pdf(picture())) is None


def test_a_tesseract_failure_gives_none_so_the_caller_can_try_something_else(monkeypatch):
    monkeypatch.setattr(ocr, "is_available", lambda: True)

    def crash(*_args, **_kwargs):
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(ocr.pytesseract, "image_to_data", crash)

    assert ocr.read_image_file(as_png(picture())) is None


def test_a_file_that_is_not_a_picture_is_rejected(monkeypatch):
    monkeypatch.setattr(ocr, "is_available", lambda: True)

    with pytest.raises(OcrInputError, match="Could not open that image"):
        ocr.read_image_file(b"\x89PNG\r\n\x1a\n not really a picture")


def test_a_picture_with_too_many_pixels_is_refused(monkeypatch):
    monkeypatch.setattr(ocr, "is_available", lambda: True)
    monkeypatch.setattr(ocr, "MAX_PIXELS", 1000)

    with pytest.raises(OcrInputError, match="too large"):
        ocr.read_image_file(as_png(picture()))


def test_a_broken_pdf_is_rejected(monkeypatch):
    monkeypatch.setattr(ocr, "is_available", lambda: True)

    with pytest.raises(OcrInputError, match="Could not open that PDF"):
        ocr.read_pdf_file(b"%PDF-1.4 not really a pdf")


# --- really running Tesseract -----------------------------------------------


@needs_tesseract
def test_reads_a_clear_picture_of_text():
    result = ocr.read_image_file(as_png(picture()))

    assert result is not None
    assert result.is_good
    assert result.text.splitlines() == LINES


@needs_tesseract
def test_a_blank_picture_gives_no_words():
    result = ocr.read_image_file(as_png(Image.new("RGB", (600, 300), "white")))

    assert result is not None
    assert result.text == ""
    assert result.words == 0
    assert not result.is_good


@needs_tesseract
def test_a_small_picture_is_enlarged_so_it_can_still_be_read():
    result = ocr.read_image_file(as_png(picture(lines=LINES[:1], size=(500, 100))))

    assert result is not None
    assert "Backend Engineer" in result.text


@needs_tesseract
def test_reads_a_scanned_pdf_page_by_page():
    pages = [picture(LINES[:1]), picture(LINES[1:2])]
    out = io.BytesIO()
    pages[0].save(out, "PDF", save_all=True, append_images=pages[1:])

    result = ocr.read_pdf_file(out.getvalue())

    assert result is not None
    assert "Backend Engineer at Acme" in result.text
    assert "We use Python and FastAPI" in result.text
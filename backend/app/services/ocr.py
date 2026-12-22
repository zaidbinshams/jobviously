"""Reading text out of pictures with Tesseract, a free OCR program that runs on our own server.

Nothing is sent anywhere and no quota is used. Tesseract is very good at screenshots and clean scans and
weak at crooked, blurry or badly lit photos, so every result comes with a confidence score and the caller
decides whether it is good enough (job_file.py falls back to Gemini when it is not).
"""

import io
import shutil
from dataclasses import dataclass

import pypdfium2
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

LANGUAGES = "eng"
TIMEOUT_S = 30  # per page
MAX_PAGES = 5  # the same page limit as PDFs elsewhere
MAX_PIXELS = 40_000_000  # refuse absurdly large pictures before they use all the memory
PDF_DPI = 200  # sharp enough for small print, small enough to be quick
SMALL_WIDTH = 700  # narrower pictures are enlarged, since Tesseract struggles with tiny letters

# A result is "good" when Tesseract was sure of most words. Below this the picture is probably a photo.
GOOD_CONFIDENCE = 85.0
GOOD_MIN_WORDS = 8


class OcrInputError(Exception):
    """The picture itself cannot be opened. The message is safe to show the user."""


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float  # 0 to 100: the average of how sure Tesseract was about each word
    words: int

    @property
    def is_good(self) -> bool:
        return self.confidence >= GOOD_CONFIDENCE and self.words >= GOOD_MIN_WORDS


def is_available() -> bool:
    """Tesseract is a separate program (not a Python package), so it may not be installed."""
    return shutil.which(pytesseract.pytesseract.tesseract_cmd) is not None


def _prepare(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image)  # phone photos are often stored sideways
    image = image.convert("L")  # grey: colour only adds noise
    if image.width < SMALL_WIDTH:
        factor = SMALL_WIDTH / image.width
        image = image.resize((SMALL_WIDTH, max(1, round(image.height * factor))), Image.Resampling.LANCZOS)
    return image


def _read(image: Image.Image) -> OcrResult:
    data = pytesseract.image_to_data(
        _prepare(image), lang=LANGUAGES, output_type=pytesseract.Output.DICT, timeout=TIMEOUT_S
    )
    lines: dict[tuple[int, int, int], list[str]] = {}
    scores: list[float] = []
    for i, word in enumerate(data["text"]):
        word = word.strip()
        confidence = float(data["conf"][i])
        if not word or confidence < 0:  # -1 marks layout boxes that are not words
            continue
        lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(word)
        scores.append(confidence)

    # Lines in reading order; a blank line between paragraphs and blocks.
    out: list[str] = []
    previous: tuple[int, int] | None = None
    for (block, paragraph, _line), words in lines.items():
        if previous is not None and previous != (block, paragraph):
            out.append("")
        out.append(" ".join(words))
        previous = (block, paragraph)

    average = sum(scores) / len(scores) if scores else 0.0
    return OcrResult("\n".join(out), average, len(scores))


def _combine(results: list[OcrResult]) -> OcrResult:
    words = sum(r.words for r in results)
    total = sum(r.confidence * r.words for r in results)
    return OcrResult("\n\n".join(r.text for r in results if r.text), total / words if words else 0.0, words)


def read_image_file(data: bytes) -> OcrResult | None:
    """OCR a PNG, JPEG or WebP. None means Tesseract is not installed or failed; try something else."""
    if not is_available():
        return None
    try:
        image = Image.open(io.BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise OcrInputError("That image is too large to read. Try a smaller picture.")
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise OcrInputError("Could not open that image. It may be corrupted.") from exc
    return _safe(lambda: _read(image))


def read_pdf_file(data: bytes) -> OcrResult | None:
    """OCR the first pages of a scanned PDF. None means Tesseract is not installed or failed."""
    if not is_available():
        return None
    try:
        document = pypdfium2.PdfDocument(data)
        pages = [document[i] for i in range(min(len(document), MAX_PAGES))]
        images = [page.render(scale=PDF_DPI / 72).to_pil() for page in pages]
    except Exception as exc:  # pypdfium2 raises its own error types for damaged files
        raise OcrInputError("Could not open that PDF. It may be corrupted.") from exc
    return _safe(lambda: _combine([_read(image) for image in images]))


def _safe(run) -> OcrResult | None:
    try:
        return run()
    except (pytesseract.TesseractError, pytesseract.TesseractNotFoundError, RuntimeError):
        # A timeout or a crash inside Tesseract: let the caller use its fallback.
        return None
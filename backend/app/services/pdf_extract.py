"""Extract plain text from an uploaded PDF, with safety limits."""

import io

import pdfplumber

from app.schemas.importing import PdfTextResult

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PAGES = 5
MIN_TEXT_CHARS = 50  # fewer characters than this -> probably a scanned PDF

# How wide a gap (in points) must be to count as a space between words.
# LaTeX-made PDFs contain no real space characters, only small cursor jumps,
# and pdfplumber's default of 3 glues many words together. 1.5 splits those
# gaps without breaking words apart at normal letter kerning.
X_TOLERANCE = 1.5


class PdfExtractionError(Exception):
    """A problem with the uploaded file, with a message safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def extract_text(data: bytes) -> PdfTextResult:
    if len(data) > MAX_PDF_BYTES:
        raise PdfExtractionError("That PDF is larger than 5 MB.", status_code=413)

    if b"%PDF-" not in data[:1024]:
        raise PdfExtractionError("That file is not a PDF.", status_code=415)

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            if page_count > MAX_PAGES:
                raise PdfExtractionError(
                    f"That PDF has {page_count} pages. The limit is {MAX_PAGES}."
                )
            pages = [
                page.extract_text(x_tolerance=X_TOLERANCE) or ""
                for page in pdf.pages
            ]
    except PdfExtractionError:
        raise
    except Exception as exc:  # corrupted, encrypted, unreadable...
        raise PdfExtractionError(
            "Could not read this PDF. It may be corrupted or password-protected."
        ) from exc

    text = "\n\n".join(page.strip() for page in pages).strip()
    return PdfTextResult(
        text=text,
        page_count=page_count,
        looks_scanned=len(text) < MIN_TEXT_CHARS,
    )
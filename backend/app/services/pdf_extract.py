"""Extract plain text and clickable links from an uploaded PDF, with safety limits."""

import io

import pdfplumber

from app.schemas.importing import PdfLink, PdfTextResult

MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_PAGES = 5
MIN_TEXT_CHARS = 50  # fewer characters than this -> probably a scanned PDF
MAX_LINKS = 50

# How wide a gap (in points) must be to count as a space between words.
# LaTeX-made PDFs contain no real space characters, only small cursor jumps,
# and pdfplumber's default of 3 glues many words together. 1.5 splits those
# gaps without breaking words apart at normal letter kerning.
X_TOLERANCE = 1.5

LINK_PREFIXES = ("http://", "https://", "mailto:")


class PdfExtractionError(Exception):
    """A problem with the uploaded file, with a message safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def _text_in(page, box) -> str:
    return (page.crop(box).extract_text(x_tolerance=X_TOLERANCE) or "").strip()


def _extract_links(page) -> list[PdfLink]:
    """Find clickable links (like a 'GitHub' label) and the text they sit on.

    The URL behind a clickable word is stored separately from the page text, so
    plain text extraction never sees it.
    """
    found = []
    for link in page.hyperlinks:
        try:
            url = (link.get("uri") or "").strip()
            if not url.lower().startswith(LINK_PREFIXES):
                continue

            left = max(link["x0"], 0)
            right = min(link["x1"], page.width)
            top = max(link["top"], 0)
            bottom = min(link["bottom"], page.height)
            if right <= left or bottom <= top:
                continue

            label = _text_in(page, (left, top, right, bottom))
            # A full-width strip through the middle of the link's box gives us
            # the whole line, without touching the lines above and below.
            margin = (bottom - top) * 0.25
            line = _text_in(page, (0, top + margin, page.width, bottom - margin))
            found.append(PdfLink(url=url, text=label or line, line=line))
        except Exception:  # one odd link must not break the whole extraction
            continue
    return found


def extract_text(data: bytes) -> PdfTextResult:
    if len(data) > MAX_PDF_BYTES:
        raise PdfExtractionError("That PDF is larger than 5 MB.", status_code=413)

    if b"%PDF-" not in data[:1024]:
        raise PdfExtractionError("That file is not a PDF.", status_code=415)

    links: list[PdfLink] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            page_count = len(pdf.pages)
            if page_count > MAX_PAGES:
                raise PdfExtractionError(
                    f"That PDF has {page_count} pages. The limit is {MAX_PAGES}."
                )
            pages = []
            for page in pdf.pages:
                pages.append(page.extract_text(x_tolerance=X_TOLERANCE) or "")
                links.extend(_extract_links(page))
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
        links=links[:MAX_LINKS],
    )
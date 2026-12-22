"""Reading an uploaded resume: a PDF with real text, or a scan or photo of a resume.

A PDF with selectable text is read by plain code, and its clickable links are kept. A scanned PDF, or a
picture (PNG, JPEG, WebP), has no text to extract, so it is read by OCR (Tesseract, on our own server).
Only when OCR is not confident, as with a blurry phone photo, does Gemini read the picture instead.
Either way the text then goes through the same import as any other resume, and the user reviews the draft.

A picture has no clickable links, so a link shown only as a word such as "GitHub" is lost. A web address
printed on the page is read like any other text.
"""

from app.schemas.importing import PdfTextResult
from app.services import job_file, pdf_extract
from app.services.pdf_extract import MAX_PDF_BYTES, MIN_TEXT_CHARS, PdfExtractionError

UNKNOWN_MESSAGE = (
    "That file is not a PDF or a picture. Upload your resume as a PDF, or as a PNG, JPEG or WebP image."
)
NOTHING_FOUND_MESSAGE = (
    "Could not find any readable text in that file. Try a clearer scan or photo, or upload a text-based PDF."
)
TOO_LITTLE_MESSAGE = (
    "Could not read enough text from that file to be a resume. "
    "Try a clearer scan or photo, or upload a text-based PDF."
)

READ_INSTRUCTION = (
    "Transcribe all the text in this resume, exactly as written. Keep the line breaks, section headings "
    "and bullet points (use '- ' for bullets). Where the page has two columns, read one whole column "
    "from top to bottom before the next. Copy every email address, phone number and web address exactly. "
    "Do not summarise, translate, correct, add or explain anything. If a word cannot be read, write "
    "[illegible]. If the document contains no readable text, reply with exactly: NO_TEXT"
)


def read_resume(data: bytes) -> PdfTextResult:
    """The text of an uploaded resume, with where it came from (`read_by`)."""
    if len(data) > MAX_PDF_BYTES:
        kind = "PDF" if b"%PDF-" in data[:1024] else "file"
        raise PdfExtractionError(f"That {kind} is larger than 5 MB.", status_code=413)

    if b"%PDF-" in data[:1024]:
        pdf = pdf_extract.extract_text(data)
        if not pdf.looks_scanned:
            return pdf
        return _from_picture(data, "application/pdf", page_count=pdf.page_count)

    mime_type = job_file.image_type(data)
    if mime_type is None:
        raise PdfExtractionError(UNKNOWN_MESSAGE, status_code=415)
    return _from_picture(data, mime_type, page_count=1)


def _from_picture(data: bytes, mime_type: str, page_count: int) -> PdfTextResult:
    try:
        found = job_file.read_picture(data, mime_type, READ_INSTRUCTION, NOTHING_FOUND_MESSAGE)
    except job_file.JobFileError as exc:
        raise PdfExtractionError(str(exc), status_code=exc.status_code) from exc
    if len(found.text) < MIN_TEXT_CHARS:
        raise PdfExtractionError(TOO_LITTLE_MESSAGE)
    return PdfTextResult(text=found.text, page_count=page_count, looks_scanned=False, read_by=found.read_by)
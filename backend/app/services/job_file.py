"""Reading the text of an uploaded job description (a PDF or a plain text file).

The text is only returned so the user can check it and save it as a job; the file is not kept.
"""

import re

from app.services import pdf_extract
from app.services.pdf_extract import PdfExtractionError

MAX_FILE_BYTES = 5 * 1024 * 1024  # PDFs: the same limit as resumes
MAX_TEXT_FILE_BYTES = 1024 * 1024  # a job description is a few thousand characters

TEXT_EXTENSIONS = (".txt", ".text", ".md")
WORD_EXTENSIONS = (".doc", ".docx", ".rtf", ".odt", ".pages")

WORD_MESSAGE = (
    "Word files (.doc, .docx) are not supported yet. "
    "Save the job description as a PDF or a .txt file, or paste the text."
)
UNKNOWN_MESSAGE = "Upload a PDF or a plain text (.txt) file, or paste the job description."


class JobFileError(Exception):
    """A problem with the uploaded file, with a message safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def _tidy(text: str) -> str:
    """One kind of line ending, no trailing spaces, and at most one blank line in a row."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _decode(data: bytes) -> str:
    if b"\x00" in data[:4096]:
        raise JobFileError("That file does not look like a text file.", status_code=415)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Notepad and older tools on Windows save as cp1252 ("smart" quotes, long dashes).
        return data.decode("cp1252", errors="replace")


def extract_job_text(filename: str, data: bytes) -> str:
    """The text of an uploaded PDF or text file, tidied up and ready to review."""
    name = filename.lower()

    if data[:1024].find(b"%PDF-") != -1:
        if len(data) > MAX_FILE_BYTES:
            raise JobFileError("That PDF is larger than 5 MB.", status_code=413)
        try:
            pdf = pdf_extract.extract_text(data)
        except PdfExtractionError as exc:
            raise JobFileError(str(exc), exc.status_code) from exc
        if pdf.looks_scanned:
            raise JobFileError(
                "This PDF looks scanned (no selectable text). Paste the job description instead."
            )
        return _tidy(pdf.text)

    if name.endswith(WORD_EXTENSIONS):
        raise JobFileError(WORD_MESSAGE, status_code=415)
    if not name.endswith(TEXT_EXTENSIONS):
        raise JobFileError(UNKNOWN_MESSAGE, status_code=415)

    if len(data) > MAX_TEXT_FILE_BYTES:
        raise JobFileError("That text file is larger than 1 MB.", status_code=413)
    text = _tidy(_decode(data))
    if not text:
        raise JobFileError("That file is empty.")
    return text
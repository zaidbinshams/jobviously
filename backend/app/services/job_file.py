"""Reading the text of an uploaded job description.

Supported: PDF, Word (.docx), plain text, and scans or photos (images, or PDFs with no real text).
Ordinary files are read by plain code. Scans and photos have no text to extract, so they are read by OCR
(Tesseract, on our own server). Only when OCR is not confident, as with a blurry phone photo, Gemini reads
the picture instead. The text is only returned so the user can check it and save it as a job; the file is
not kept.
"""

import re
import zipfile
from dataclasses import dataclass
from io import BytesIO
from typing import Literal
from xml.etree import ElementTree

from app.services import gemini, ocr, pdf_extract
from app.services.pdf_extract import PdfExtractionError

MAX_FILE_BYTES = 5 * 1024 * 1024  # PDFs, Word files and images (PDFs: the same limit as resumes)
MAX_TEXT_FILE_BYTES = 1024 * 1024  # a job description is a few thousand characters
MAX_DOCX_XML_BYTES = 10 * 1024 * 1024  # the document inside a .docx, once unzipped (guards zip bombs)

TEXT_EXTENSIONS = (".txt", ".text", ".md")
OLD_WORD_EXTENSIONS = (".doc", ".rtf", ".odt", ".pages")

OLD_WORD_MESSAGE = (
    "Old-style Word files (.doc), .rtf and .odt are not supported. "
    "In Word, use Save As and choose .docx or PDF, or paste the text."
)
UNKNOWN_MESSAGE = (
    "Upload a PDF, Word (.docx), text (.txt) or image (.png, .jpg) file, or paste the job description."
)
BAD_DOCX_MESSAGE = "Could not read this Word file. It may be corrupted or password-protected."
NOTHING_FOUND_MESSAGE = "Could not find any readable text in that file. Paste the job description instead."

IMAGE_TYPES = {  # first bytes of the file -> what to tell Gemini it is
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
}

READ_INSTRUCTION = (
    "Transcribe all the text in this job posting, exactly as written. Keep the line breaks, "
    "headings and bullet points (use '- ' for bullets). Do not summarise, translate, correct, "
    "add or explain anything. If a word cannot be read, write [illegible]. "
    "If the document contains no readable text, reply with exactly: NO_TEXT"
)

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


class JobFileError(Exception):
    """A problem with the uploaded file, with a message safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


ReadBy = Literal["text", "ocr", "ai"]


@dataclass(frozen=True)
class JobFileResult:
    text: str
    # "text": taken straight from the file. "ocr" or "ai": read from a picture, so it may contain mistakes.
    read_by: ReadBy = "text"


def _tidy(text: str) -> str:
    """One kind of line ending, no trailing spaces, and at most one blank line in a row."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _too_big(kind: str) -> JobFileError:
    return JobFileError(f"That {kind} is larger than 5 MB.", status_code=413)


# --- plain text -------------------------------------------------------------


def _decode(data: bytes) -> str:
    if b"\x00" in data[:4096]:
        raise JobFileError("That file does not look like a text file.", status_code=415)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Notepad and older tools on Windows save as cp1252 ("smart" quotes, long dashes).
        return data.decode("cp1252", errors="replace")


def _read_text_file(data: bytes) -> JobFileResult:
    if len(data) > MAX_TEXT_FILE_BYTES:
        raise JobFileError("That text file is larger than 1 MB.", status_code=413)
    text = _tidy(_decode(data))
    if not text:
        raise JobFileError("That file is empty.")
    return JobFileResult(text)


# --- Word (.docx) -----------------------------------------------------------
# A .docx is a zip file of XML files. The text is in word/document.xml, so no extra library is needed.


def _paragraph_text(paragraph: ElementTree.Element) -> str:
    parts: list[str] = []

    def collect(element: ElementTree.Element) -> None:
        for child in element:
            # Text boxes hold their own paragraphs (read separately); "Fallback" is a second copy.
            if child.tag in (_W + "txbxContent", _FALLBACK):
                continue
            if child.tag == _W + "t":
                parts.append(child.text or "")
            elif child.tag == _W + "tab":
                parts.append("\t")
            elif child.tag in (_W + "br", _W + "cr"):
                parts.append("\n")
            elif child.tag == _W + "noBreakHyphen":
                parts.append("-")
            else:
                collect(child)

    collect(paragraph)
    text = "".join(parts)
    if _is_list_item(paragraph) and text.strip():
        text = "- " + text
    return text


def _is_list_item(paragraph: ElementTree.Element) -> bool:
    """Word marks a list item either with numbering on the paragraph itself or with a list style."""
    if paragraph.find(f"{_W}pPr/{_W}numPr") is not None:
        return True
    style = paragraph.find(f"{_W}pPr/{_W}pStyle")
    return style is not None and style.get(_W + "val", "").lower().startswith("list")


def _read_docx(data: bytes) -> JobFileResult:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise JobFileError("That Word file is too large to read.", status_code=413)
            root = ElementTree.fromstring(archive.read(info))
    except JobFileError:
        raise
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, RuntimeError, OSError) as exc:
        raise JobFileError(BAD_DOCX_MESSAGE) from exc

    lines: list[str] = []

    def walk(element: ElementTree.Element) -> None:
        for child in element:
            if child.tag == _FALLBACK:
                continue
            if child.tag == _W + "p":
                lines.append(_paragraph_text(child))
            walk(child)

    walk(root)
    text = _tidy("\n".join(lines))
    if not text:
        raise JobFileError("That Word file has no text in it.")
    return JobFileResult(text)


# --- scans and photos -------------------------------------------------------


def _read_with_ai(data: bytes, mime_type: str, instruction: str, nothing_found: str) -> JobFileResult:
    reply = gemini.transcribe(data, mime_type, instruction)
    # Models sometimes wrap the answer in a code block even when told not to.
    reply = re.sub(r"^```[a-z]*\n|\n```$", "", reply.strip())
    text = _tidy(reply)
    if not text or text == "NO_TEXT":
        raise JobFileError(nothing_found)
    return JobFileResult(text, read_by="ai")


def read_picture(
    data: bytes,
    mime_type: str,
    instruction: str = READ_INSTRUCTION,
    nothing_found: str = NOTHING_FOUND_MESSAGE,
) -> JobFileResult:
    """OCR first (free, private, no quota). Gemini only when OCR is not confident about what it read.

    Resume import uses this too, with its own instruction for Gemini and its own message for "no text".
    """
    try:
        if mime_type == "application/pdf":
            found = ocr.read_pdf_file(data)
        else:
            found = ocr.read_image_file(data)
    except ocr.OcrInputError as exc:
        raise JobFileError(str(exc)) from exc

    text = _tidy(found.text) if found else ""
    if found and found.is_good and text:
        return JobFileResult(text, read_by="ocr")

    try:
        return _read_with_ai(data, mime_type, instruction, nothing_found)
    except gemini.GeminiError:
        # No key, no quota, or Gemini is down: a rough OCR result is better than nothing.
        if text:
            return JobFileResult(text, read_by="ocr")
        raise


def image_type(data: bytes) -> str | None:
    for signature, mime_type in IMAGE_TYPES.items():
        if data.startswith(signature):
            return mime_type
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


# --- PDF --------------------------------------------------------------------


def _read_pdf(data: bytes) -> JobFileResult:
    try:
        pdf = pdf_extract.extract_text(data)
    except PdfExtractionError as exc:
        raise JobFileError(str(exc), exc.status_code) from exc
    if pdf.looks_scanned:
        return read_picture(data, "application/pdf")
    return JobFileResult(_tidy(pdf.text))


# --- entry point ------------------------------------------------------------


def extract_job_text(filename: str, data: bytes) -> JobFileResult:
    """The text of an uploaded file, tidied up and ready for the user to review."""
    name = filename.lower()

    # What the file really is comes from its first bytes; the name is only a fallback.
    if data[:1024].find(b"%PDF-") != -1:
        if len(data) > MAX_FILE_BYTES:
            raise _too_big("PDF")
        return _read_pdf(data)

    image_type_found = image_type(data)
    if image_type_found is not None:
        if len(data) > MAX_FILE_BYTES:
            raise _too_big("image")
        return read_picture(data, image_type_found)

    if name.endswith(".docx") or (data.startswith(b"PK\x03\x04") and _has_document_xml(data)):
        if len(data) > MAX_FILE_BYTES:
            raise _too_big("Word file")
        return _read_docx(data)

    if name.endswith(OLD_WORD_EXTENSIONS):
        raise JobFileError(OLD_WORD_MESSAGE, status_code=415)
    if name.endswith(TEXT_EXTENSIONS):
        return _read_text_file(data)
    raise JobFileError(UNKNOWN_MESSAGE, status_code=415)


def _has_document_xml(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False
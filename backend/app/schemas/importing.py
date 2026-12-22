from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.profile import Profile


class PdfLink(BaseModel):
    """A clickable link found inside the PDF (its URL is not part of the text)."""

    url: str
    text: str  # the words that are clickable, e.g. "GitHub"
    line: str  # the whole line the link sits on, to show what it belongs to


class PdfTextResult(BaseModel):
    """What we managed to read from an uploaded PDF."""

    text: str
    page_count: int
    # True when almost no text was found (probably a scan or an image-only PDF).
    looks_scanned: bool
    links: list[PdfLink] = Field(default_factory=list)
    # "text": taken straight from the file. "ocr" or "ai": read from a scan or photo, so it may contain mistakes.
    read_by: Literal["text", "ocr", "ai"] = "text"


class ProfileImportResult(BaseModel):
    """A draft profile for the user to review. Nothing is saved yet."""

    profile: Profile
    # Things the user should double-check, e.g. text that is not in the resume.
    warnings: list[str] = Field(default_factory=list)
    # How the resume was read. "ocr" and "ai" mean it came from a scan or photo and may contain misread words.
    read_by: Literal["text", "ocr", "ai"] = "text"
from pydantic import BaseModel


class PdfTextResult(BaseModel):
    """What we managed to read from an uploaded PDF."""

    text: str
    page_count: int
    # True when almost no text was found (probably a scan or an image-only PDF).
    looks_scanned: bool
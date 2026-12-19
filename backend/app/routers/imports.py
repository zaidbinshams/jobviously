from fastapi import APIRouter, HTTPException, UploadFile

from app.schemas.importing import PdfTextResult
from app.services import pdf_extract
from app.services.pdf_extract import MAX_PDF_BYTES, PdfExtractionError

router = APIRouter(prefix="/api/profile/import", tags=["profile import"])


@router.post("/text", response_model=PdfTextResult)
def extract_pdf_text(file: UploadFile) -> PdfTextResult:
    """Read an uploaded PDF and return its plain text (nothing is stored)."""
    # Read one byte past the limit so oversized files are detected without
    # loading the whole upload into memory.
    data = file.file.read(MAX_PDF_BYTES + 1)
    try:
        return pdf_extract.extract_text(data)
    except PdfExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
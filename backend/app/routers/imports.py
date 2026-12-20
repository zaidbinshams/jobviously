from fastapi import APIRouter, HTTPException, UploadFile

from app.schemas.importing import PdfTextResult, ProfileImportResult
from app.services import pdf_extract, profile_import
from app.services.pdf_extract import MAX_PDF_BYTES, PdfExtractionError

router = APIRouter(prefix="/api/profile/import", tags=["profile import"])


def _read_pdf(file: UploadFile) -> PdfTextResult:
    """Read the upload (up to the size limit) and extract its text and links."""
    # Read one byte past the limit so oversized files are detected without
    # loading the whole upload into memory.
    data = file.file.read(MAX_PDF_BYTES + 1)
    try:
        return pdf_extract.extract_text(data)
    except PdfExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/text", response_model=PdfTextResult)
def extract_pdf_text(file: UploadFile) -> PdfTextResult:
    """Read an uploaded PDF and return its text and links (nothing is stored)."""
    return _read_pdf(file)


@router.post("", response_model=ProfileImportResult)
def import_profile_from_pdf(file: UploadFile) -> ProfileImportResult:
    """Turn an uploaded resume PDF into a draft profile to review.

    Nothing is saved here. Review the draft, then save it with PUT /api/profile.
    """
    pdf = _read_pdf(file)
    if pdf.looks_scanned:
        raise HTTPException(
            status_code=422,
            detail="This PDF looks scanned (no selectable text). "
            "Scanned resumes are not supported yet.",
        )
    return profile_import.import_profile(pdf)
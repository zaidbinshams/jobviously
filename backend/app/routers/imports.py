from fastapi import APIRouter, HTTPException, UploadFile

from app.limits import AI_LIMITS
from app.schemas.importing import PdfTextResult, ProfileImportResult
from app.services import profile_import, resume_file
from app.services.pdf_extract import MAX_PDF_BYTES, PdfExtractionError

router = APIRouter(prefix="/api/profile/import", tags=["profile import"])


def _read_resume(file: UploadFile) -> PdfTextResult:
    """Read the upload (up to the size limit) and extract its text and links."""
    # Read one byte past the limit so oversized files are detected without
    # loading the whole upload into memory.
    data = file.file.read(MAX_PDF_BYTES + 1)
    try:
        return resume_file.read_resume(data)
    except PdfExtractionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/text", response_model=PdfTextResult, dependencies=AI_LIMITS)
def extract_pdf_text(file: UploadFile) -> PdfTextResult:
    """Read an uploaded resume and return its text and links (nothing is stored).

    A PDF with real text is read directly. A scanned PDF or a picture (PNG, JPEG, WebP) is read by OCR,
    or by AI when OCR is unsure, and `read_by` says which.
    """
    return _read_resume(file)


@router.post("", response_model=ProfileImportResult, dependencies=AI_LIMITS)
def import_profile_from_pdf(file: UploadFile) -> ProfileImportResult:
    """Turn an uploaded resume (a PDF, or a scan or photo of one) into a draft profile to review.

    Nothing is saved here. Review the draft, then save it with PUT /api/profile.
    """
    return profile_import.import_profile(_read_resume(file))
from fastapi import APIRouter, HTTPException, Response, UploadFile, status

from app.deps import Conn, SessionId
from app.schemas.analysis import JobAnalysis
from app.schemas.jobs import MAX_JOBS_PER_SESSION, Job, JobFileText, JobInput, JobSummary
from app.services import job_file, job_store, profile_store
from app.services.matching import analyze_job

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

NOT_FOUND = HTTPException(status_code=404, detail="Job not found.")


@router.get("", response_model=list[JobSummary])
def list_jobs(session_id: SessionId, conn: Conn) -> list[JobSummary]:
    """This session's saved jobs, newest first (without the description text)."""
    return job_store.list_jobs(conn, session_id)


@router.post("", response_model=Job, status_code=status.HTTP_201_CREATED)
def create_job(data: JobInput, session_id: SessionId, conn: Conn) -> Job:
    """Save a new job description."""
    try:
        return job_store.create_job(conn, session_id, data)
    except job_store.JobLimitReached:
        raise HTTPException(
            status_code=409,
            detail=f"You can save up to {MAX_JOBS_PER_SESSION} jobs. "
            "Delete one to add another.",
        )


@router.post("/extract-text", response_model=JobFileText)
def extract_job_text(file: UploadFile) -> JobFileText:
    """Read an uploaded file and return its text, to review and save as a job.

    PDF, Word (.docx), plain text, and scans or photos (read by OCR, or by AI when OCR is unsure) are supported.
    Nothing is stored here: save the job afterwards with POST /api/jobs.
    """
    # Read one byte past the biggest allowed file, so an oversized upload is noticed
    # without loading all of it into memory.
    data = file.file.read(job_file.MAX_FILE_BYTES + 1)
    try:
        result = job_file.extract_job_text(file.filename or "", data)
        return JobFileText(text=result.text, read_by=result.read_by)
    except job_file.JobFileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/{job_id}", response_model=Job)
def read_job(job_id: str, session_id: SessionId, conn: Conn) -> Job:
    """One saved job, with its full description text."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    return job


@router.put("/{job_id}", response_model=Job)
def update_job(job_id: str, data: JobInput, session_id: SessionId, conn: Conn) -> Job:
    """Change a saved job's title, company or description."""
    job = job_store.update_job(conn, session_id, job_id, data)
    if job is None:
        raise NOT_FOUND
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, session_id: SessionId, conn: Conn) -> Response:
    """Delete a saved job."""
    if not job_store.delete_job(conn, session_id, job_id):
        raise NOT_FOUND
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{job_id}/analysis", response_model=JobAnalysis)
def analyze(job_id: str, session_id: SessionId, conn: Conn) -> JobAnalysis:
    """Compare the saved profile with this job: match score, and which skills are found or missing."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    profile = profile_store.get_profile(conn, session_id)
    if profile is None:
        raise HTTPException(
            status_code=409,
            detail="Import and save your profile first, then analyze a job.",
        )
    return analyze_job(profile, job)
import re
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response, UploadFile, status

from app.deps import Conn, SessionId
from app.limits import AI_LIMITS, BUILD_LIMITS
from app.schemas.analysis import JobAnalysis, KeywordMatch, SkillChoiceInput, SkillInput
from app.schemas.jobs import MAX_JOBS_PER_SESSION, Job, JobFileText, JobInput, JobSummary
from app.schemas.profile import Profile
from app.schemas.tailoring import Tailoring, TailoringSummary
from app.services import (
    job_file,
    job_store,
    latex_compile,
    latex_fit,
    latex_render,
    layout_store,
    profile_skills,
    profile_store,
    skill_choices,
    tailoring,
    tailoring_store,
)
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


@router.post("/extract-text", response_model=JobFileText, dependencies=AI_LIMITS)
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


def _job_and_profile(conn: Conn, session_id: str, job_id: str) -> tuple[Job, Profile]:
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    profile = profile_store.get_profile(conn, session_id)
    if profile is None:
        raise HTTPException(
            status_code=409,
            detail="Import and save your profile first, then analyze a job.",
        )
    return job, profile


def _analysis(conn: Conn, job: Job, profile: Profile) -> JobAnalysis:
    return analyze_job(profile, job, skill_choices.get_choices(conn, job.id))


def _keyword_of_job(conn: Conn, job: Job, profile: Profile, skill: str) -> KeywordMatch:
    """The analysis row for a skill. Only skills this job description really asks for can be decided on."""
    for keyword in _analysis(conn, job, profile).keywords:
        if keyword.name == skill:
            return keyword
    raise HTTPException(status_code=422, detail="That skill is not in this job description.")


@router.get("/{job_id}/analysis", response_model=JobAnalysis)
def analyze(job_id: str, session_id: SessionId, conn: Conn) -> JobAnalysis:
    """Compare the saved profile with this job: match score, and which skills are found or missing."""
    job, profile = _job_and_profile(conn, session_id, job_id)
    return _analysis(conn, job, profile)


@router.put("/{job_id}/skill-choice", response_model=JobAnalysis)
def choose_for_skill(job_id: str, data: SkillChoiceInput, session_id: SessionId, conn: Conn) -> JobAnalysis:
    """Add a missing skill for this job only ("this_job"), ignore it ("ignored"), or undo (null)."""
    job, profile = _job_and_profile(conn, session_id, job_id)
    if _keyword_of_job(conn, job, profile, data.skill).in_profile:
        raise HTTPException(status_code=422, detail="Your profile already shows that skill.")
    skill_choices.set_choice(conn, job.id, data.skill, data.choice)
    return _analysis(conn, job, profile)


@router.post("/{job_id}/add-skill-to-profile", response_model=JobAnalysis)
def add_skill_to_profile(job_id: str, data: SkillInput, session_id: SessionId, conn: Conn) -> JobAnalysis:
    """Add a missing skill to the profile for good, tagged as added by the user."""
    job, profile = _job_and_profile(conn, session_id, job_id)
    if not _keyword_of_job(conn, job, profile, data.skill).in_profile:
        profile = profile_store.save_profile(conn, session_id, profile_skills.add_skill(profile, data.skill))
        # The skill is in the profile now, so a decision made for this job alone is no longer needed.
        skill_choices.set_choice(conn, job.id, data.skill, None)
    return _analysis(conn, job, profile)


@router.post("/{job_id}/tailor", response_model=Tailoring, status_code=status.HTTP_201_CREATED, dependencies=AI_LIMITS)
def tailor_job(job_id: str, session_id: SessionId, conn: Conn) -> Tailoring:
    """Ask the AI to pick, order and reword what the profile says for this job. Saved as a new version."""
    job, profile = _job_and_profile(conn, session_id, job_id)
    choices = skill_choices.get_choices(conn, job.id)
    job_skills = sorted(skill for skill, choice in choices.items() if choice == "this_job")
    resume = tailoring.tailor(profile, job, job_skills)
    return tailoring_store.save(conn, job.id, resume)


@router.get("/{job_id}/tailoring", response_model=Tailoring)
def read_tailoring(job_id: str, session_id: SessionId, conn: Conn) -> Tailoring:
    """The latest tailored resume saved for this job."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    saved = tailoring_store.get_latest(conn, job.id)
    if saved is None:
        raise HTTPException(status_code=404, detail="This job has no tailored resume yet.")
    return saved


NO_SUCH_VERSION = HTTPException(status_code=404, detail="This job has no saved version with that id.")


@router.get("/{job_id}/tailorings", response_model=list[TailoringSummary])
def list_tailorings(job_id: str, session_id: SessionId, conn: Conn) -> list[TailoringSummary]:
    """Every saved version of this job's tailored resume, newest first. Empty when there is none yet."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    return tailoring_store.list_versions(conn, job.id)


@router.get("/{job_id}/tailorings/{tailoring_id}", response_model=Tailoring)
def read_tailoring_version(job_id: str, tailoring_id: str, session_id: SessionId, conn: Conn) -> Tailoring:
    """One saved version of this job's tailored resume."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    saved = tailoring_store.get(conn, job.id, tailoring_id)
    if saved is None:
        raise NO_SUCH_VERSION
    return saved


@router.delete("/{job_id}/tailorings/{tailoring_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tailoring_version(job_id: str, tailoring_id: str, session_id: SessionId, conn: Conn) -> Response:
    """Delete one saved version. The profile and the other versions are not touched."""
    job = job_store.get_job(conn, session_id, job_id)
    if job is None:
        raise NOT_FOUND
    if not tailoring_store.delete(conn, job.id, tailoring_id):
        raise NO_SUCH_VERSION
    return Response(status_code=status.HTTP_204_NO_CONTENT)


Layout = Literal["classic", "mine"]
LayoutParam = Annotated[
    Layout, Query(description="'classic' is Jobviously's own layout. 'mine' is the layout you uploaded.")
]


VersionParam = Annotated[
    str | None,
    Query(description="The id of a saved version to download. Leave it out for the latest one."),
]


def _resume_source(
    conn: Conn, session_id: str, job_id: str, layout: Layout, version: str | None = None
) -> tuple[Profile, str]:
    """The LaTeX source of this job's tailored resume in the chosen layout, and the profile it was made from."""
    job, profile = _job_and_profile(conn, session_id, job_id)
    if version is None:
        saved = tailoring_store.get_latest(conn, job.id)
        if saved is None:
            raise HTTPException(status_code=404, detail="This job has no tailored resume yet.")
    else:
        saved = tailoring_store.get(conn, job.id, version)
        if saved is None:
            raise NO_SUCH_VERSION
    custom = None
    if layout == "mine":
        custom = layout_store.get(conn, session_id)
        if custom is None:
            raise HTTPException(status_code=409, detail="You have not uploaded a layout yet.")
    try:
        if custom is None:
            return profile, latex_render.render_classic(profile, saved.resume)
        return profile, latex_render.render_template(custom.template, profile, saved.resume)
    except latex_render.TemplateProblem as exc:
        # A problem in Jobviously's own layout is our bug. A problem in the user's layout is theirs to fix.
        raise HTTPException(status_code=500 if custom is None else 422, detail=str(exc)) from exc


def _file_name(profile: Profile, extension: str) -> str:
    """A download name such as 'Jane Doe resume.pdf', using plain letters only."""
    name = re.sub(r"[^A-Za-z0-9 _-]", "", profile.contact.name).strip()
    return f"{name} resume.{extension}" if name else f"resume.{extension}"


FitParam = Annotated[
    bool,
    Query(description="Tighten the spacing until the resume fits on one page. The words are never changed."),
]


def _fit_headers(fitted: latex_fit.Fitted) -> dict[str, str]:
    """What the page needs to say about the fitting: how long it came out, what was tightened, how much is over."""
    headers = {"X-Page-Count": str(fitted.pages)}
    if fitted.changes:
        headers["X-Fit-Changes"] = ",".join(fitted.changes)
    if fitted.overflow_lines:
        headers["X-Overflow-Lines"] = str(fitted.overflow_lines)
    return headers


@router.get(
    "/{job_id}/tailoring/latex",
    dependencies=BUILD_LIMITS,
    response_class=Response,
    responses={200: {"content": {"application/x-tex": {}}, "description": "The LaTeX source of the tailored resume."}},
)
def download_latex(
    job_id: str,
    session_id: SessionId,
    conn: Conn,
    layout: LayoutParam = "classic",
    fit: FitParam = True,
    version: VersionParam = None,
) -> Response:
    """The tailored resume as LaTeX source, to edit or compile yourself.

    With `fit` on, this is the same source the PDF is built from, including any spacing that was tightened.
    If the server cannot build a PDF, the source as it is comes back.
    """
    profile, source = _resume_source(conn, session_id, job_id, layout, version)
    headers = {"Content-Disposition": f'attachment; filename="{_file_name(profile, "tex")}"'}
    if fit:
        try:
            fitted = latex_fit.fit_to_one_page(source)
            source = fitted.source
            headers.update(_fit_headers(fitted))
        except latex_compile.LatexError:
            pass  # a source that does not build is still worth downloading, to see why
    return Response(content=source, media_type="application/x-tex", headers=headers)


@router.get(
    "/{job_id}/tailoring/pdf",
    dependencies=BUILD_LIMITS,
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "The tailored resume as a PDF."}},
)
def download_pdf(
    job_id: str,
    session_id: SessionId,
    conn: Conn,
    layout: LayoutParam = "classic",
    fit: FitParam = True,
    version: VersionParam = None,
) -> Response:
    """The tailored resume as a PDF.

    The page count is sent in the X-Page-Count header. If the resume is longer than one page and `fit` is on, the
    spacing is tightened step by step until it fits (X-Fit-Changes says what was tightened). If it still does not fit,
    the tightest version comes back with X-Overflow-Lines, the number of lines on the extra pages.
    """
    profile, source = _resume_source(conn, session_id, job_id, layout, version)
    try:
        fitted = latex_fit.fit_to_one_page(source) if fit else latex_fit.build(source)
    except latex_compile.LatexError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return Response(
        content=fitted.pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_file_name(profile, "pdf")}"', **_fit_headers(fitted)},
    )
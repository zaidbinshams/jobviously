import re

from fastapi import APIRouter, HTTPException, Response, UploadFile, status

from app.deps import Conn, SessionId
from app.limits import AI_LIMITS, BUILD_LIMITS
from app.schemas.layout import CustomLayout, LayoutStatus
from app.schemas.profile import Profile
from app.services import latex_compile, latex_render, layout_check, layout_convert, layout_source, layout_store, profile_store

router = APIRouter(prefix="/api/layout", tags=["layout"])


def _profile(conn: Conn, session_id: str) -> Profile:
    profile = profile_store.get_profile(conn, session_id)
    if profile is None:
        raise HTTPException(status_code=409, detail="Import and save your profile first, then upload a layout.")
    return profile


def _file_name(name: str | None) -> str:
    """The uploaded file's name, kept to plain characters and a sensible length."""
    base = re.split(r"[\\/]", name or "")[-1]
    clean = re.sub(r"[^A-Za-z0-9 ._-]", "", base).strip()
    return clean[:80] or "layout.tex"


@router.get("", response_model=LayoutStatus)
def read_layout(session_id: SessionId, conn: Conn) -> LayoutStatus:
    """The layout this session uploaded, if any."""
    stored = layout_store.get(conn, session_id)
    return LayoutStatus(custom=None if stored is None else stored.to_custom())


@router.post("", response_model=CustomLayout, status_code=status.HTTP_201_CREATED, dependencies=AI_LIMITS)
def upload_layout(file: UploadFile, session_id: SessionId, conn: Conn) -> CustomLayout:
    """Turn an uploaded LaTeX resume (.tex) into a layout. Replaces an earlier one.

    The AI makes a template from the file. Code then fills it with your profile, checks the result and builds a PDF
    before anything is saved. This can take up to a minute.
    """
    profile = _profile(conn, session_id)
    # Read one byte past the limit, so an oversized upload is noticed without loading all of it.
    data = file.file.read(layout_source.MAX_SOURCE_BYTES + 1)
    try:
        source, notes = layout_source.read_source(file.filename or "", data)
        converted = layout_convert.convert(source, profile, notes)
    except layout_source.LayoutError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    saved = layout_store.save(
        conn,
        session_id,
        name=_file_name(file.filename),
        template=converted.template,
        pages=converted.pages,
        notes=converted.notes,
        left_out=converted.left_out,
    )
    return saved.to_custom()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_layout(session_id: SessionId, conn: Conn) -> Response:
    """Remove the uploaded layout. Jobviously's own layout stays available."""
    if not layout_store.delete(conn, session_id):
        raise HTTPException(status_code=404, detail="You have not uploaded a layout.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/preview",
    dependencies=BUILD_LIMITS,
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "The whole profile in the uploaded layout."}},
)
def preview_layout(session_id: SessionId, conn: Conn) -> Response:
    """A PDF of your whole profile in your uploaded layout, to compare with your original resume."""
    profile = _profile(conn, session_id)
    stored = layout_store.get(conn, session_id)
    if stored is None:
        raise HTTPException(status_code=409, detail="You have not uploaded a layout yet.")
    try:
        source = latex_render.render_template(stored.template, profile, layout_check.resume_from_profile(profile))
    except latex_render.TemplateProblem as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        built = latex_compile.compile_pdf(source)
    except latex_compile.LatexError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    name = re.sub(r"[^A-Za-z0-9 _-]", "", profile.contact.name).strip()
    return Response(
        content=built.pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{name + " " if name else ""}layout preview.pdf"',
            "X-Page-Count": str(built.pages),
        },
    )
from fastapi import APIRouter, Response, status

from app.deps import Conn, SessionId
from app.services import session_store

router = APIRouter(prefix="/api/session", tags=["session"])


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def erase_session(session_id: SessionId, conn: Conn) -> Response:
    """Delete everything stored for this session: the profile, all jobs and tailored resumes, and the layout.

    This cannot be undone. It is safe to call when nothing is stored.
    """
    session_store.erase(conn, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
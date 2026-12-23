from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.deps import Conn, SessionId
from app.limits import limit_restore
from app.schemas.backup import Backup
from app.services import session_store

router = APIRouter(prefix="/api/session", tags=["session"])


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def erase_session(session_id: SessionId, conn: Conn) -> Response:
    """Delete everything stored for this session: the profile, all jobs and tailored resumes, and the layout.

    This cannot be undone. It is safe to call when nothing is stored.
    """
    session_store.erase(conn, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/export", response_model=Backup)
def export_session(session_id: SessionId, conn: Conn) -> Backup:
    """Everything restorable about this session as one snapshot: the profile, jobs, skill choices and tailored resumes.

    The browser keeps the latest snapshot so it can put it back if the server is reset. The uploaded layout is not
    included. An empty session gives an empty snapshot.
    """
    return session_store.export(conn, session_id)


@router.put(
    "/restore",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(limit_restore)],
    responses={409: {"description": "This session already has saved data, or an id in the snapshot is taken."}},
)
def restore_session(backup: Backup, session_id: SessionId, conn: Conn) -> Response:
    """Put a snapshot from /export back into a session that has nothing saved. All of it is saved, or none of it.

    Refused with 409 when the session already has a profile or any job, so a restore can never overwrite
    newer work.
    """
    try:
        session_store.restore(conn, session_id, backup)
    except session_store.SessionNotEmpty:
        raise HTTPException(status.HTTP_409_CONFLICT, "This browser already has saved data, so nothing was restored.")
    except session_store.IdAlreadyUsed:
        raise HTTPException(status.HTTP_409_CONFLICT, "The saved copy clashes with data already on the server, so nothing was restored.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
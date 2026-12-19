from fastapi import APIRouter, HTTPException

from app.deps import Conn, SessionId
from app.schemas.profile import Profile
from app.services import profile_store

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=Profile)
def read_profile(session_id: SessionId, conn: Conn) -> Profile:
    """Return this session's saved master profile."""
    profile = profile_store.get_profile(conn, session_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="No profile saved yet.")
    return profile


@router.put("", response_model=Profile)
def write_profile(profile: Profile, session_id: SessionId, conn: Conn) -> Profile:
    """Create or replace this session's master profile."""
    return profile_store.save_profile(conn, session_id, profile)
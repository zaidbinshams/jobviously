"""The snapshot a browser keeps of its data, so it can be put back if the free server is reset.

It holds the profile, the saved jobs, the choices made about missing skills and the tailored resumes. It does
not hold the uploaded layout: a layout is checked and converted on the server, and a template sent back from a
browser would skip those checks, so the layout has to be uploaded again.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.analysis import SkillChoice
from app.schemas.jobs import COMPANY_MAX, MAX_JOBS_PER_SESSION, TEXT_MAX, TEXT_MIN, TITLE_MAX
from app.schemas.profile import Profile
from app.schemas.tailoring import TailoredResume

ID_PATTERN = r"^[A-Za-z0-9]{6,32}$"
MAX_SKILL_CHOICES = 300
SKILL_MAX = 100
# Kept in step with tailoring_store.MAX_VERSIONS (a test checks it).
MAX_TAILORINGS = 10


class BackupTailoring(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=ID_PATTERN)
    created_at: datetime
    resume: TailoredResume


class BackupJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=ID_PATTERN)
    title: str = Field(min_length=1, max_length=TITLE_MAX)
    company: str = Field(default="", max_length=COMPANY_MAX)
    text: str = Field(min_length=TEXT_MIN, max_length=TEXT_MAX)
    created_at: datetime
    updated_at: datetime
    skill_choices: dict[str, SkillChoice] = Field(default_factory=dict, max_length=MAX_SKILL_CHOICES)
    tailorings: list[BackupTailoring] = Field(default_factory=list, max_length=MAX_TAILORINGS)


class Backup(BaseModel):
    """Everything restorable about one session. `version` lets later versions of the app read old snapshots."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1, le=1)
    saved_at: datetime
    profile: Profile | None = None
    jobs: list[BackupJob] = Field(default_factory=list, max_length=MAX_JOBS_PER_SESSION)

    @property
    def is_empty(self) -> bool:
        return self.profile is None and not self.jobs
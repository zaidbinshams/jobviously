"""Tailoring a profile to one job.

Two groups of models live here:

* The *plan* is what Gemini fills in. It only refers to profile items by their ids
  (plus the new wording of a bullet), so it has nothing to invent a company or a
  skill with.
* The *tailored resume* is what our code builds from the plan and the profile, and
  what the app saves and shows. Every name, date and skill in it is copied from the
  profile by code.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlanBullet(_Plan):
    id: str = Field(description="The id of one of this entry's bullets.")
    text: str = Field(
        description="The bullet as it should appear. Copy the original exactly unless rewording it helps."
    )
    reason: str = Field(description='Why the wording changed, in one short sentence. "" if the text is unchanged.')


class PlanEntry(_Plan):
    id: str = Field(description="The id of a profile entry to include.")
    bullets: list[PlanBullet] = Field(description="The bullets to keep, most relevant first.")


class PlanSkillGroup(_Plan):
    id: str = Field(description="The id of a skill group to include.")
    skill_ids: list[str] = Field(description="The ids of the skills to keep in this group, most relevant first.")


class TailoringPlan(_Plan):
    overview: str = Field(description="Two sentences at most: what you emphasised for this job and why.")
    experience: list[PlanEntry] = Field(description="Roles that matter for this job, most relevant first.")
    additional_experience: list[PlanEntry] = Field(
        description="Roles that are not relevant to this job at all. Keep them short."
    )
    leadership: list[PlanEntry]
    projects: list[PlanEntry]
    skill_groups: list[PlanSkillGroup]
    achievement_ids: list[str]
    certification_ids: list[str]


# --- What the app saves and shows ---


class TailoredBullet(BaseModel):
    id: str
    text: str
    # The bullet as saved in the profile, so a change can always be compared with it.
    original: str
    changed: bool
    # Why the wording changed. "" when it did not.
    reason: str
    # True when this bullet is not in the same place relative to the other kept bullets as in the profile.
    reordered: bool = False


class TailoredEntry(BaseModel):
    id: str
    # A role ("Software Intern, Acme Corp") or a project name.
    heading: str
    # Dates and place for a role, or the technologies of a project. May be "".
    meta: str
    bullets: list[TailoredBullet]
    # Set when tailoring moved a role from one list to the other.
    moved_from: Literal["experience", "additional_experience"] | None = None
    # True when this entry is not in the same place relative to the other kept entries as in the profile.
    reordered: bool = False


class TailoredSkillGroup(BaseModel):
    category: str
    skills: list[str]


class DroppedItem(BaseModel):
    """Something in the profile that this tailored resume leaves out."""

    section: str
    label: str


class RejectedRewording(BaseModel):
    """A rewording the AI proposed that Jobviously refused, because it added something new. The original was kept."""

    # The role or project the bullet belongs to.
    entry: str
    original: str
    proposed: str
    problems: list[str]


class TailoredResume(BaseModel):
    overview: str
    experience: list[TailoredEntry]
    additional_experience: list[TailoredEntry]
    leadership: list[TailoredEntry]
    projects: list[TailoredEntry]
    skill_groups: list[TailoredSkillGroup]
    # Skills the user added for this job only. They are not in the profile.
    job_skills: list[str]
    achievements: list[str]
    certifications: list[str]
    dropped: list[DroppedItem]
    # Rewordings that were refused. The bullet shows its original wording instead.
    rejected: list[RejectedRewording] = Field(default_factory=list)
    # Things in Gemini's answer that our code could not use (for example an id that is not in the profile).
    warnings: list[str]


class Tailoring(BaseModel):
    """A saved tailored resume for one job."""

    id: str
    job_id: str
    created_at: datetime
    resume: TailoredResume


class TailoringSummary(BaseModel):
    """One line of a job's list of saved versions."""

    id: str
    job_id: str
    created_at: datetime
    # How many bullets the AI reworded in this version.
    bullets_reworded: int
    # The AI's own note on what it emphasised. May be "".
    overview: str
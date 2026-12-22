"""What the app says about how a profile matches a job description."""

from typing import Literal

from pydantic import BaseModel, Field

# What the user decided about a skill the profile lacks: use it on this job's resume only, or leave it out.
SkillChoice = Literal["this_job", "ignored"]


class KeywordMatch(BaseModel):
    """One skill the job description asks for, and whether the profile shows it."""

    name: str
    importance: Literal["required", "preferred"]
    mentions: int
    in_profile: bool
    # Where in the profile the skill shows, e.g. "Skills: Languages". Empty if it is missing.
    evidence: list[str]
    # The user's decision for this job, for a skill the profile lacks. None until they decide.
    choice: SkillChoice | None = None


class JobAnalysis(BaseModel):
    job_id: str
    # 0-100, or null when no known skills were found in the description (nothing to score).
    score: int | None
    # Required skills first, then preferred; the most mentioned first within each.
    keywords: list[KeywordMatch]
    # Skills the profile shows, plus skills the user added for this job only.
    matched_count: int
    total_count: int


class SkillChoiceInput(BaseModel):
    """Decide what to do with a missing skill for one job. A choice of null undoes an earlier decision."""

    skill: str = Field(min_length=1, max_length=60)
    choice: SkillChoice | None


class SkillInput(BaseModel):
    """A skill, by the name Jobviously shows for it."""

    skill: str = Field(min_length=1, max_length=60)
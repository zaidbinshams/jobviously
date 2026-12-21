"""What the app says about how a profile matches a job description."""

from typing import Literal

from pydantic import BaseModel


class KeywordMatch(BaseModel):
    """One skill the job description asks for, and whether the profile shows it."""

    name: str
    importance: Literal["required", "preferred"]
    mentions: int
    in_profile: bool
    # Where in the profile the skill shows, e.g. "Skills: Languages". Empty if it is missing.
    evidence: list[str]


class JobAnalysis(BaseModel):
    job_id: str
    # 0-100, or null when no known skills were found in the description (nothing to score).
    score: int | None
    # Required skills first, then preferred; the most mentioned first within each.
    keywords: list[KeywordMatch]
    matched_count: int
    total_count: int
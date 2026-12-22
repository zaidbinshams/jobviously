"""Job descriptions the user saves to analyze their resume against."""

from datetime import datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TITLE_MAX = 120
COMPANY_MAX = 120
TEXT_MIN = 30  # shorter than this is not a job description
TEXT_MAX = 20_000  # roughly 3,000 words: longer than any real posting
MAX_JOBS_PER_SESSION = 50


class JobInput(BaseModel):
    """What the user sends when saving or editing a job."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=TITLE_MAX)
    company: str = Field(default="", max_length=COMPANY_MAX)
    text: str = Field(min_length=TEXT_MIN, max_length=TEXT_MAX)


class JobSummary(BaseModel):
    """A job as shown in the list: everything except the long description text."""

    id: str
    title: str
    company: str
    created_at: datetime
    updated_at: datetime


class Job(JobSummary):
    text: str


class JobFileText(BaseModel):
    """The text read from an uploaded job description file. Nothing is saved."""

    text: str
    # Where the text came from. "ocr" and "ai" mean it was read from a picture and may contain mistakes.
    read_by: Literal["text", "ocr", "ai"]
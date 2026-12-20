"""The master profile: the single source of truth for everything the app may say.

Every item has a stable `id` (so the tailoring agent can cite items instead of
retyping them) and a `source` tag (so we always know whether the user's resume
or the user's later additions produced it).
"""

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["resume", "user_added"]


def new_id() -> str:
    """Short unique id, e.g. 'a3f9c2d1'."""
    return uuid4().hex[:8]


class _Item(BaseModel):
    """Base for anything the tailoring agent can select or cite."""

    # Reject unexpected keys, so malformed model output fails loudly.
    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=new_id)
    source: Source = "resume"


class Bullet(_Item):
    text: str


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    url: str


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: list[Link] = Field(default_factory=list)


class Education(_Item):
    institution: str
    degree: str
    start: str = ""
    end: str = ""
    grade: str = ""


class Experience(_Item):
    """Used for jobs, internships, leadership roles and additional experience."""

    company: str
    role: str
    location: str = ""
    start: str = ""
    end: str = ""
    bullets: list[Bullet] = Field(default_factory=list)


class Project(_Item):
    name: str
    tech: list[str] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)
    bullets: list[Bullet] = Field(default_factory=list)


class Skill(_Item):
    name: str


class SkillGroup(_Item):
    category: str
    skills: list[Skill] = Field(default_factory=list)


class Achievement(_Item):
    text: str


class Certification(_Item):
    name: str
    issuer: str = ""
    date: str = ""
    link: str = ""  # e.g. a link to the certificate


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact: Contact = Field(default_factory=Contact)
    education: list[Education] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    # Roles that matter little for a given job. Where an item belongs can
    # change per job: tailoring may move it into `experience` when relevant.
    additional_experience: list[Experience] = Field(default_factory=list)
    leadership: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skill_groups: list[SkillGroup] = Field(default_factory=list)
    achievements: list[Achievement] = Field(default_factory=list)
    certifications: list[Certification] = Field(default_factory=list)
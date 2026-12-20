"""The shape Gemini fills in when reading a resume.

This is deliberately simpler than `Profile`: no ids and no `source` tag, because
Gemini should never invent those. Our code converts a draft into a `Profile`
and assigns them. Every field is required, so Gemini must state "" or [] for
anything the resume does not contain, instead of silently leaving it out.
"""

from pydantic import BaseModel, ConfigDict, Field


class _Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DraftLink(_Draft):
    label: str = Field(description="Short name such as GitHub, LinkedIn, Live.")
    url: str


class DraftContact(_Draft):
    name: str
    email: str
    phone: str
    location: str
    links: list[DraftLink] = Field(
        description="Portfolio, GitHub, LinkedIn and similar links in the header."
    )


class DraftEducation(_Draft):
    institution: str
    degree: str
    start: str = Field(description='Start date as written, or "".')
    end: str = Field(
        description='End or graduation date as written ("June 2027"), or "".'
    )
    grade: str = Field(description='Grade as written, e.g. "CGPA: 8.12", or "".')


class DraftExperience(_Draft):
    company: str
    role: str
    location: str = Field(description='e.g. "Remote", or "".')
    start: str = Field(description='Start date as written ("May 2025"), or "".')
    end: str = Field(description='End date as written ("July 2025", "Present"), or "".')
    bullets: list[str]


class DraftProject(_Draft):
    name: str
    tech: list[str] = Field(description="Technologies listed next to the project name.")
    links: list[DraftLink] = Field(
        description="Only links taken from the provided hidden-links list "
        "or URLs visible in the text."
    )
    bullets: list[str]


class DraftSkillGroup(_Draft):
    category: str = Field(description='e.g. "Languages".')
    skills: list[str]


class DraftCertification(_Draft):
    name: str
    issuer: str = Field(description='Issuing organisation as written, or "".')
    date: str = Field(description='Date as written, or "".')
    link: str = Field(
        description="Link to the certificate, only from the provided hidden-links "
        'list or a URL visible in the text, or "".'
    )


class ProfileDraft(_Draft):
    contact: DraftContact
    education: list[DraftEducation]
    experience: list[DraftExperience] = Field(
        description="Entries under the resume's Experience heading."
    )
    additional_experience: list[DraftExperience] = Field(
        description="Entries under an Additional Experience (or similar) heading."
    )
    leadership: list[DraftExperience] = Field(
        description="Role entries under a Leadership heading."
    )
    projects: list[DraftProject]
    skill_groups: list[DraftSkillGroup]
    achievements: list[str] = Field(
        description="Awards and achievements, one string each."
    )
    certifications: list[DraftCertification]
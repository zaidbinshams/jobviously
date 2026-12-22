"""Turning resume data into text that is safe to put in a LaTeX file.

Every value that reaches a template goes through `tex()` here, so a stray `&`, `%` or `\\` in a
bullet can neither break the file nor add LaTeX commands to it.
"""

import re
from typing import Any

from app.schemas.profile import Experience, Profile, Project
from app.schemas.tailoring import TailoredEntry, TailoredResume

_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    '"': r"\textquotedbl{}",
    "`": r"\textasciigrave{}",
    "\u2022": r"\textbullet{}",
    "\u00a0": " ",
}
_INVISIBLE = dict.fromkeys(
    [*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF]
)
_URL_CHARS = re.compile(r"^[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+$")
_BARE_DOMAIN = re.compile(r"^[\w-]+(\.[\w-]+)+(/|$)")
MAX_URL = 500
ADDED_SKILLS_CATEGORY = "Other skills"


def tex(text: str) -> str:
    """Escape one piece of text. Line breaks and runs of spaces become single spaces."""
    text = text.translate(_INVISIBLE)
    text = " ".join(text.split())
    return "".join(_ESCAPES.get(ch, ch) for ch in text)


def safe_url(url: str) -> str | None:
    """A web or mail address that is safe inside \\href{...}, or None when it is not."""
    url = url.strip()
    if not url or len(url) > MAX_URL:
        return None
    if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", url) and _BARE_DOMAIN.match(url):
        url = "https://" + url
    scheme = url.split(":", 1)[0].lower()
    if scheme not in ("http", "https", "mailto") or not _URL_CHARS.match(url):
        return None
    return url.replace("%", r"\%").replace("#", r"\#")


def _dates(start: str, end: str) -> str:
    return " -- ".join(tex(part) for part in (start, end) if part.strip())


def _role(item: Experience, bullets: list[str]) -> dict[str, Any]:
    return {
        "role": tex(item.role),
        "company": tex(item.company),
        "location": tex(item.location),
        "dates": _dates(item.start, item.end),
        "bullets": [tex(b) for b in bullets],
    }


def _entries(
    entries: list[TailoredEntry], known: dict[str, Experience | Project]
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for entry in entries:
        item = known.get(entry.id)
        bullets = [bullet.text for bullet in entry.bullets]
        if isinstance(item, Experience):
            result.append(_role(item, bullets))
        else:  # the profile changed since tailoring: show what was saved with the result
            result.append(
                {"role": tex(entry.heading), "company": "", "location": "", "dates": tex(entry.meta),
                 "bullets": [tex(b) for b in bullets]}  # fmt: skip
            )
    return result


def build_context(profile: Profile, resume: TailoredResume) -> dict[str, Any]:
    """Everything a template can use, already escaped. Details come from the profile, the choice of what to show from the tailored resume."""
    contact = profile.contact
    items: list[dict[str, Any]] = []
    if contact.email.strip():
        email_url = safe_url("mailto:" + contact.email.strip())
        items.append({"text": tex(contact.email), "url": email_url})
    for text in (contact.phone, contact.location):
        if text.strip():
            items.append({"text": tex(text), "url": None})
    for link in contact.links:
        label = link.label.strip() or re.sub(r"^[a-z]+://", "", link.url.strip())
        items.append({"text": tex(label), "url": safe_url(link.url)})

    roles: dict[str, Experience | Project] = {}
    for group in (profile.experience, profile.additional_experience, profile.leadership):
        roles.update({item.id: item for item in group})
    projects: dict[str, Experience | Project] = {item.id: item for item in profile.projects}

    project_entries = []
    for entry in resume.projects:
        item = projects.get(entry.id)
        project_entries.append(
            {
                "name": tex(item.name if isinstance(item, Project) else entry.heading),
                "tech": tex(", ".join(item.tech)) if isinstance(item, Project) else tex(entry.meta),
                "links": [
                    {"label": tex(link.label or link.url), "url": safe_url(link.url)}
                    for link in (item.links if isinstance(item, Project) else [])
                ],
                "bullets": [tex(bullet.text) for bullet in entry.bullets],
            }
        )

    skills = [{"category": tex(group.category), "names": ", ".join(tex(s) for s in group.skills)} for group in resume.skill_groups]
    if resume.job_skills:
        added = ", ".join(tex(s) for s in resume.job_skills)
        extra = next((row for row in skills if row["category"] == tex(ADDED_SKILLS_CATEGORY)), None)
        if extra:
            extra["names"] += ", " + added
        else:
            skills.append({"category": tex(ADDED_SKILLS_CATEGORY), "names": added})

    certs = {cert.name: cert for cert in profile.certifications}
    certifications = []
    for name in resume.certifications:
        cert = certs.get(name)
        details = ", ".join(tex(part) for part in ((cert.issuer, cert.date) if cert else ()) if part.strip())
        certifications.append({"name": tex(name), "details": details, "url": safe_url(cert.link) if cert and cert.link else None})

    return {
        "name": tex(contact.name) or "Resume",
        "contact": items,
        "education": [
            {"institution": tex(e.institution), "degree": tex(e.degree), "dates": _dates(e.start, e.end), "grade": tex(e.grade)}
            for e in profile.education
        ],
        "experience": _entries(resume.experience, roles),
        "projects": project_entries,
        "leadership": _entries(resume.leadership, roles),
        "skills": skills,
        "achievements": [tex(a) for a in resume.achievements],
        "certifications": certifications,
        "additional_experience": _entries(resume.additional_experience, roles),
    }
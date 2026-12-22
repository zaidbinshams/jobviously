"""Checking a template that Gemini made from the user's LaTeX file.

The LLM proposes, our code verifies. This is the "verifies" half, and it is plain code: nothing here asks an AI
whether the template is any good. The template is filled with the user's whole profile and the result is
checked for:

  * commands that read files or run programs,
  * text from the user's old resume left behind in the template (it would show up in every tailored resume),
  * the name, email address and phone number being shown,
  * every section of the profile having a place in the layout (a missing one is reported, not hidden).

It cannot judge how the layout looks. That is why the user is offered a PDF of their own resume in it.
"""

import re
from dataclasses import dataclass, field

from app.schemas.profile import Experience, Profile, Project
from app.schemas.tailoring import TailoredBullet, TailoredEntry, TailoredResume, TailoredSkillGroup
from app.services.latex_compile import forbidden_command
from app.services.latex_render import TemplateProblem, render_template
from app.services.latex_text import build_context, tex

MAX_TEMPLATE_CHARS = 200_000
_TAGS = re.compile(r"<%.*?%>|<<.*?>>|<#.*?#>", re.DOTALL)
_WINDOW = 5  # this many words in a row, copied from the resume, count as left-behind text
_MIN_PHRASE = 6  # a shorter name or phrase is too common to mean anything


@dataclass
class Checked:
    problems: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    rendered: str = ""


def unfence(text: str) -> str:
    """Gemini sometimes wraps the document in a Markdown code fence. Take the fence off."""
    lines = text.strip().splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
    return "\n".join(lines).strip() + "\n"


def resume_from_profile(profile: Profile) -> TailoredResume:
    """A 'tailored' resume that holds the whole profile, unchanged. Used to try a layout out."""

    def entry(item: Experience | Project) -> TailoredEntry:
        heading = item.name if isinstance(item, Project) else item.role
        bullets = [TailoredBullet(id=b.id, text=b.text, original=b.text, changed=False, reason="") for b in item.bullets]
        return TailoredEntry(id=item.id, heading=heading, meta="", bullets=bullets, moved_from=None)

    return TailoredResume(
        overview="",
        experience=[entry(item) for item in profile.experience],
        additional_experience=[entry(item) for item in profile.additional_experience],
        leadership=[entry(item) for item in profile.leadership],
        projects=[entry(item) for item in profile.projects],
        skill_groups=[
            TailoredSkillGroup(category=group.category, skills=[skill.name for skill in group.skills])
            for group in profile.skill_groups
            if group.skills
        ],
        job_skills=[],
        achievements=[item.text for item in profile.achievements],
        certifications=[item.name for item in profile.certifications],
        dropped=[],
        warnings=[],
    )


def literal_text(template: str) -> str:
    """The template without its placeholders: only the words that are written into it."""
    return _TAGS.sub(" ", template)


def _words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def _profile_texts(profile: Profile) -> list[str]:
    """Text of the profile that must never be written into a template."""
    contact = profile.contact
    texts = [contact.name, contact.email, contact.phone]
    for group in (profile.experience, profile.additional_experience, profile.leadership):
        for item in group:
            texts.append(item.company)
            texts.extend(bullet.text for bullet in item.bullets)
    for project in profile.projects:
        texts.append(project.name)
        texts.extend(bullet.text for bullet in project.bullets)
    texts.extend(education.institution for education in profile.education)
    texts.extend(item.text for item in profile.achievements)
    texts.extend(item.name for item in profile.certifications)
    return [text for text in texts if text.strip()]


def left_behind(profile: Profile, template: str) -> list[str]:
    """Pieces of the profile's own text that are written into the template instead of coming from a placeholder."""
    haystack = f" {_words(literal_text(template))} "
    found: list[str] = []
    for text in _profile_texts(profile):
        words = _words(text).split()
        if len(words) >= _WINDOW:
            copied = any(
                f" {' '.join(words[i : i + _WINDOW])} " in haystack for i in range(len(words) - _WINDOW + 1)
            )
        else:
            phrase = " ".join(words)
            copied = len(phrase) >= _MIN_PHRASE and f" {phrase} " in haystack
        if copied:
            found.append(text if len(text) <= 60 else text[:57] + "...")
    return found


def _sections(ctx: dict) -> list[tuple[str, list[str], dict[str, list[str]]]]:
    """For each section: the texts that must appear (or the section is left out) and details that may be missing."""

    def roles(key: str) -> tuple[list[str], dict[str, list[str]]]:
        return (
            [s for e in ctx[key] for s in (e["role"], e["company"], *e["bullets"])],
            {"dates": [e["dates"] for e in ctx[key]], "location": [e["location"] for e in ctx[key]]},
        )

    return [
        (
            "Education",
            [e["institution"] for e in ctx["education"]],
            {
                "degree": [e["degree"] for e in ctx["education"]],
                "dates": [e["dates"] for e in ctx["education"]],
                "grade": [e["grade"] for e in ctx["education"]],
            },
        ),
        ("Experience", *roles("experience")),
        (
            "Projects",
            [s for p in ctx["projects"] for s in (p["name"], *p["bullets"])],
            {"technologies": [p["tech"] for p in ctx["projects"]]},
        ),
        ("Leadership", *roles("leadership")),
        ("Skills", [s for row in ctx["skills"] for s in (row["category"], row["names"])], {}),
        ("Achievements", list(ctx["achievements"]), {}),
        ("Certifications", [c["name"] for c in ctx["certifications"]], {"details": [c["details"] for c in ctx["certifications"]]}),
        ("Additional experience", *roles("additional_experience")),
    ]


def check_template(template: str, profile: Profile) -> Checked:
    """Fill the template with the whole profile and check the result. Problems must be fixed; notes are for the user."""
    result = Checked()
    if len(template) > MAX_TEMPLATE_CHARS:
        result.problems.append("The template is far too long. A resume layout needs a few hundred lines at most.")
        return result
    for marker in ("\\documentclass", "\\begin{document}", "\\end{document}"):
        if marker not in template:
            result.problems.append(f"The template must be a complete LaTeX document. It has no {marker}.")
    command = forbidden_command(literal_text(template))
    if command:
        result.problems.append(f"The template uses {command}, which can read files or run programs. Remove it.")
    if result.problems:
        return result

    try:
        rendered = render_template(template, profile, resume_from_profile(profile))
    except TemplateProblem as exc:
        result.problems.append(str(exc))
        return result
    result.rendered = rendered
    command = forbidden_command(rendered)
    if command:
        result.problems.append(f"Filling in the template produced {command}, which can read files or run programs.")
        return result

    for text in left_behind(profile, template):
        result.problems.append(
            f"The template has text from the resume written into it: “{text}”. "
            "Every piece of the resume's content must be a placeholder."
        )

    ctx = build_context(profile, resume_from_profile(profile))
    contact = profile.contact
    for label, value in (("name", ctx["name"] if contact.name.strip() else ""), ("email address", tex(contact.email)), ("phone number", tex(contact.phone))):
        if value and value not in rendered:
            result.problems.append(
                f"The filled-in layout does not show the {label}. Print it with << name >> or loop over contact."
            )

    not_shown: list[str] = []
    for item in ctx["contact"]:
        if item["text"] not in rendered and item["text"] not in (tex(contact.email), tex(contact.phone)):
            not_shown.append(f"{item['text']} (Contact)")
    for section, required, optional in _sections(ctx):
        required = [text for text in required if text]
        if any(text not in rendered for text in required):
            result.left_out.append(section)
            continue
        for label, texts in optional.items():
            if any(text and text not in rendered for text in texts):
                not_shown.append(f"{label} ({section})")
    if not_shown:
        result.notes.append("This layout does not show: " + ", ".join(not_shown) + ".")
    return result
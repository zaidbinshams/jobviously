"""Filling a LaTeX template with a tailored resume.

A template is ordinary LaTeX with placeholders: `<< name >>` for a value and `<% for ... %>` / `<% if ... %>`
for repeats and conditions. The brackets are chosen so they never clash with LaTeX's own `{}` and `%`.
Rendering runs in Jinja's sandbox, so a template can only read the resume data it is given.
"""

from pathlib import Path

from jinja2 import StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from app.schemas.profile import Profile
from app.schemas.tailoring import TailoredResume
from app.services.latex_text import build_context

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "latex_templates"
CLASSIC = "classic"


class TemplateProblem(Exception):
    """The template could not be filled in."""


def _environment() -> SandboxedEnvironment:
    return SandboxedEnvironment(
        block_start_string="<%",
        block_end_string="%>",
        variable_start_string="<<",
        variable_end_string=">>",
        comment_start_string="<#",
        comment_end_string="#>",
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,  # values are escaped for LaTeX before they get here
        undefined=StrictUndefined,
    )


def classic_template() -> str:
    return (TEMPLATE_DIR / f"{CLASSIC}.tex").read_text(encoding="utf-8")


def render_template(template: str, profile: Profile, resume: TailoredResume) -> str:
    """The LaTeX source for this resume."""
    try:
        return _environment().from_string(template).render(**build_context(profile, resume)).strip() + "\n"
    except TemplateError as exc:
        raise TemplateProblem(f"The resume template could not be filled in: {exc}") from exc


def render_classic(profile: Profile, resume: TailoredResume) -> str:
    return render_template(classic_template(), profile, resume)
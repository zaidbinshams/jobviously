"""Tests for filling the LaTeX template. Plain code: no LaTeX needed."""

import pytest
from latex_samples import NASTY, bullet, entry, profile, resume

from app.schemas.profile import Profile
from app.services import latex_render
from app.services.latex_render import TemplateProblem, render_classic, render_template


def test_the_classic_template_is_filled_in_completely():
    source = render_classic(profile(), resume())

    assert "<<" not in source and "<%" not in source and "%>" not in source
    assert r"{\Huge\scshape Jane Q. Doe}" in source
    for heading in ("Education", "Experience", "Projects", "Skills", "Achievements", "Certifications", "Additional Experience"):
        assert rf"\section{{{heading}}}" in source
    assert r"\entryhead{Software Intern}{May 2025 -- July 2025}{Acme \& Sons}{Remote}" in source
    assert r"\textbf{Other skills:} Kubernetes" in source
    assert source.rstrip().endswith(r"\end{document}")


def test_sections_come_in_a_fixed_order_and_empty_ones_are_left_out():
    source = render_classic(profile(), resume())

    order = [source.index(rf"\section{{{name}}}") for name in ("Education", "Experience", "Projects", "Skills", "Achievements", "Certifications", "Additional Experience")]
    assert order == sorted(order)
    assert r"\section{Leadership}" not in source


def test_nothing_from_the_resume_can_add_latex_commands():
    source = render_classic(profile(), resume())

    assert NASTY not in source
    assert r"\input{" not in source
    assert r"\textbackslash{}input\{/etc/passwd\}" in source
    assert r"\textbackslash{}textbf\{budget\}" in source
    assert "javascript:" not in source


def test_a_link_that_is_not_safe_is_shown_as_plain_text():
    source = render_classic(profile(), resume())

    assert r"\href{https://github.com/j/todo}{GitHub}, Live}" in source


def test_a_bare_profile_still_renders():
    source = render_classic(Profile(), resume(experience=[], additional_experience=[], projects=[], skill_groups=[], job_skills=[], achievements=[], certifications=[]))

    assert r"\section{" not in source
    assert "Resume" in source


def test_the_template_cannot_reach_into_python():
    evil = "<< ''.__class__.__mro__[1].__subclasses__() >>"

    with pytest.raises(TemplateProblem):
        render_template(evil, profile(), resume())


def test_a_template_that_uses_an_unknown_value_is_reported():
    with pytest.raises(TemplateProblem) as error:
        render_template(r"\textbf{<< nothing_here >>}", profile(), resume())

    assert "nothing_here" in str(error.value)


def test_a_template_with_broken_syntax_is_reported():
    with pytest.raises(TemplateProblem):
        render_template("<% for x in %>", profile(), resume())


def test_the_template_file_ships_with_the_app():
    assert (latex_render.TEMPLATE_DIR / "classic.tex").is_file()


def test_every_bullet_text_reaches_the_source():
    r = resume(experience=[entry("x1", bullet("b1", "First one."), bullet("b4", "Second one."))])

    source = render_classic(profile(), r)

    assert source.index("First one.") < source.index("Second one.")
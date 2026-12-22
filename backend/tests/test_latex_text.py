"""Tests for turning resume text into LaTeX-safe text. Plain code: no LaTeX needed."""

import pytest
from latex_samples import bullet, entry, profile, resume

from app.services.latex_text import build_context, safe_url, tex


@pytest.mark.parametrize(
    ("raw", "escaped"),
    [
        ("R&D", r"R\&D"),
        ("50%", r"50\%"),
        ("$5", r"\$5"),
        ("#1", r"\#1"),
        ("snake_case", r"snake\_case"),
        ("{x}", r"\{x\}"),
        ("a~b", r"a\textasciitilde{}b"),
        ("a^b", r"a\textasciicircum{}b"),
        ("back\\slash", r"back\textbackslash{}slash"),
        ('say "hi"', r"say \textquotedbl{}hi\textquotedbl{}"),
        ("C++ and C#", r"C++ and C\#"),
        ("plain text", "plain text"),
        ("en – dash and “quotes”", "en – dash and “quotes”"),
    ],
)
def test_special_characters_are_escaped(raw, escaped):
    assert tex(raw) == escaped


def test_a_latex_command_in_the_text_becomes_plain_text():
    out = tex(r"\input{/etc/passwd} \write18{rm -rf /}")

    assert "\\input" not in out.replace(r"\textbackslash{}input", "")
    assert out.startswith(r"\textbackslash{}input\{/etc/passwd\}")


def test_line_breaks_runs_of_spaces_and_invisible_characters_are_tidied():
    assert tex("a\n\n  b\u00a0c\u200bd\x00e") == "a b cde"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/j/todo", "https://github.com/j/todo"),
        ("github.com/janedoe", "https://github.com/janedoe"),
        ("mailto:jane@example.com", "mailto:jane@example.com"),
        ("https://jane.dev/a%20b#top", r"https://jane.dev/a\%20b\#top"),
        ("javascript:alert(1)", None),
        ("file:///etc/passwd", None),
        ("https://x.com/a b", None),
        ("https://x.com/}\\write18{", None),
        ("", None),
        ("not a link", None),
    ],
)
def test_only_safe_links_are_kept(url, expected):
    assert safe_url(url) == expected


def test_the_context_copies_details_from_the_profile_and_escapes_them():
    ctx = build_context(profile(), resume())

    assert ctx["name"] == "Jane Q. Doe"
    assert ctx["contact"][0] == {"text": "jane@example.com", "url": "mailto:jane@example.com"}
    assert {"text": "GitHub", "url": "https://github.com/janedoe"} in ctx["contact"]
    assert ctx["education"][0]["dates"] == "2023 -- June 2027"
    role = ctx["experience"][0]
    assert (role["role"], role["company"], role["dates"]) == ("Software Intern", r"Acme \& Sons", "May 2025 -- July 2025")
    assert r"50\%" in role["bullets"][0] and r"\textbackslash{}input" in role["bullets"][0]


def test_a_project_shows_its_tech_and_only_its_safe_links():
    project = build_context(profile(), resume())["projects"][0]

    assert project["tech"] == "TypeScript, React"
    assert project["links"] == [{"label": "GitHub", "url": "https://github.com/j/todo"}, {"label": "Live", "url": None}]


def test_skills_chosen_for_this_job_appear_as_an_ordinary_row():
    skills = build_context(profile(), resume())["skills"]

    assert skills == [{"category": "Languages", "names": "Python, C++"}, {"category": "Other skills", "names": "Kubernetes"}]


def test_job_skills_join_an_existing_other_skills_row():
    skills = build_context(profile(), resume(skill_groups=[{"category": "Other skills", "skills": ["Go"]}]))["skills"]

    assert skills == [{"category": "Other skills", "names": "Go, Kubernetes"}]


def test_a_certification_brings_its_issuer_date_and_link_from_the_profile():
    cert = build_context(profile(), resume())["certifications"][0]

    assert cert == {"name": "Cloud Basics", "details": "Example Academy, 2025", "url": "https://drive.example.com/cert-123"}


def test_a_role_deleted_from_the_profile_is_still_shown_from_the_saved_result():
    gone = resume(experience=[entry("gone", bullet("b9", "Did a thing."), heading="Analyst, Old Co", meta="2020")])

    role = build_context(profile(), gone)["experience"][0]

    assert (role["role"], role["dates"], role["bullets"]) == ("Analyst, Old Co", "2020", ["Did a thing."])


def test_a_missing_name_falls_back_to_a_title():
    nameless = profile().model_copy(update={"contact": profile().contact.model_copy(update={"name": ""})})

    assert build_context(nameless, resume())["name"] == "Resume"
"""Tests for checking a template made from the user's file. Plain code: no LaTeX and no AI needed."""

import pytest
from layout_samples import PROFILE, TEMPLATE, profile, without_section

from app.schemas.profile import Profile
from app.services.layout_check import (
    check_template,
    left_behind,
    literal_text,
    resume_from_profile,
    unfence,
)
from app.services.latex_text import build_context


def check(template: str, prof: Profile | None = None):
    return check_template(template, prof or profile())


def test_a_good_template_passes_with_nothing_left_out():
    checked = check(TEMPLATE)

    assert checked.problems == []
    assert checked.left_out == []
    assert checked.notes == []
    assert r"\resumeSubheading" in checked.rendered
    assert "Jane Q. Doe" in checked.rendered and r"Acme \& Sons" in checked.rendered


def test_the_whole_profile_is_shown_in_a_good_template():
    ctx = build_context(profile(), resume_from_profile(profile()))
    rendered = check(TEMPLATE).rendered

    for role in ctx["experience"]:
        assert all(bullet in rendered for bullet in role["bullets"])
    assert "Built a task tracker with offline support and reminders." in rendered
    assert r"\textbf{Languages}{: Python, C++}" in rendered
    assert "Cloud Practitioner --- Example Academy, 2025" in rendered


def test_the_resume_made_for_a_trial_holds_every_item_unchanged():
    resume = resume_from_profile(profile())

    assert [entry.id for entry in resume.experience] == ["x1"]
    assert [b.text for b in resume.experience[0].bullets] == [b["text"] for b in PROFILE["experience"][0]["bullets"]]
    assert resume.skill_groups[0].skills == ["Python", "C++"]
    assert resume.job_skills == [] and resume.dropped == []


# --- text from the old resume left in the template ---


def test_a_bullet_written_into_the_template_is_found():
    leftover = TEMPLATE.replace("\\resumeItem{<< b >>}", "\\resumeItem{Built a billing dashboard used by the finance team every week.}", 1)

    checked = check(leftover)

    assert any("Built a billing dashboard" in problem and "placeholder" in problem for problem in checked.problems)


def test_a_slightly_changed_copy_of_a_bullet_is_still_found():
    leftover = TEMPLATE.replace("\\resumeItem{<< a >>}", "\\resumeItem{\\textbf{Won first place} at the college hackathon!}")

    assert any("college hackathon" in problem for problem in check(leftover).problems)


@pytest.mark.parametrize("text", ["Jane Q. Doe", "jane@example.com", "+1 555 010 0101", "Acme \\& Sons", "Example University", "Todo Tracker"])
def test_a_name_or_detail_written_into_the_template_is_found(text):
    leftover = TEMPLATE.replace("\\begin{document}", f"\\begin{{document}}\n{text}\n", 1)

    assert check(leftover).problems


def test_labels_and_headings_are_not_mistaken_for_left_behind_text():
    assert left_behind(profile(), TEMPLATE) == []
    assert "Technical Skills" in literal_text(TEMPLATE)


def test_text_inside_placeholders_does_not_count_as_written_in():
    template = TEMPLATE.replace("<< name >>", "<< name >><# Jane Q. Doe #>")

    assert check(template).problems == []


# --- what the layout must show ---


@pytest.mark.parametrize(
    ("what", "template"),
    [
        ("name", TEMPLATE.replace("<< name >>", "")),
        ("email address", TEMPLATE.replace("<% for item in contact %>", "<% for item in contact if '@' not in item.text %>")),
        ("phone number", TEMPLATE.replace("<% for item in contact %>", "<% for item in contact if '555' not in item.text %>")),
    ],
)
def test_a_layout_that_hides_the_name_or_contact_details_is_a_problem(what, template):
    assert any(f"does not show the {what}" in problem for problem in check(template).problems)


def test_a_section_the_layout_has_no_place_for_is_reported_not_hidden():
    checked = check(without_section(TEMPLATE, "certifications"))

    assert checked.problems == []
    assert checked.left_out == ["Certifications"]


def test_several_missing_sections_are_all_reported():
    template = without_section(without_section(TEMPLATE, "achievements"), "leadership")

    assert check(template).left_out == ["Leadership", "Achievements"]


def test_a_section_that_drops_its_bullets_counts_as_missing():
    template = TEMPLATE.replace("\\resumeItem{<< b >>}", "", 1)  # the first loop of bullets: experience

    assert "Experience" in check(template).left_out


def test_details_a_layout_leaves_out_are_a_note_and_not_a_missing_section():
    template = TEMPLATE.replace("{<< e.degree >>}{<< e.grade >>}", "{<< e.degree >>}{}")

    checked = check(template)

    assert checked.problems == [] and checked.left_out == []
    assert checked.notes == ["This layout does not show: grade (Education)."]


def test_a_contact_link_the_layout_does_not_show_is_a_note():
    template = TEMPLATE.replace("<% for item in contact %>", "<% for item in contact[:4] %>")

    assert check(template).notes == ["This layout does not show: LinkedIn (Contact)."]


def test_an_empty_profile_has_nothing_to_show_and_nothing_to_report():
    checked = check(TEMPLATE, Profile())

    assert checked.problems == [] and checked.left_out == [] and checked.notes == []


# --- unsafe or broken templates ---


@pytest.mark.parametrize("command", ["\\input{/etc/passwd}", "\\immediate\\write18{ls}", "\\openin3=x", "\\catcode`\\|=0"])
def test_commands_that_read_files_or_run_programs_are_refused(command):
    unsafe = TEMPLATE.replace("\\begin{document}", f"\\begin{{document}}\n{command}\n", 1)

    assert any("can read files or run programs" in problem for problem in check(unsafe).problems)


def test_a_command_built_by_the_template_language_is_still_caught():
    sneaky = TEMPLATE.replace("\\begin{document}", "\\begin{document}\n<< '\\x5cinput{/etc/passwd}' >>", 1)

    checked = check(sneaky)

    assert any("can read files or run programs" in problem for problem in checked.problems)


def test_the_template_language_cannot_reach_into_python():
    evil = TEMPLATE.replace("<< name >>", "<< ''.__class__.__mro__ >>")

    assert any("could not be filled in" in problem for problem in check(evil).problems)


def test_an_unknown_value_is_reported_by_name():
    broken = TEMPLATE.replace("<< name >>", "<< full_name >>")

    problems = check(broken).problems

    assert len(problems) == 1 and "full_name" in problems[0]


def test_a_syntax_error_is_reported():
    assert check(TEMPLATE.replace("<% endif %>", "", 1)).problems


@pytest.mark.parametrize("missing", ["\\documentclass", "\\begin{document}", "\\end{document}"])
def test_a_template_must_be_a_complete_document(missing):
    broken = TEMPLATE.replace(missing, "", 1)

    assert any(missing in problem for problem in check(broken).problems)


def test_a_huge_template_is_refused():
    assert check(TEMPLATE + "% " + "x" * 200_000).problems


def test_a_markdown_fence_around_the_document_is_taken_off():
    assert unfence("```latex\n\\documentclass{article}\n```").strip() == "\\documentclass{article}"
    assert unfence("\\documentclass{article}").strip() == "\\documentclass{article}"
"""Tests that build real PDFs from an uploaded layout. They need Tectonic (or pdflatex) and are skipped without one."""

import io

import pdfplumber
import pytest
from layout_samples import SOURCE, TEMPLATE, profile, without_section

from app.services.latex_compile import compile_pdf, find_engine
from app.services.latex_render import render_template
from app.services.layout_check import check_template, resume_from_profile
from app.services.layout_source import read_source

needs_latex = pytest.mark.skipif(find_engine() is None, reason="Tectonic or pdflatex is not installed")


def words(pdf: bytes) -> list[str]:
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        return " ".join(page.extract_text() or "" for page in document.pages).split()


@needs_latex
def test_the_sample_layout_rebuilds_the_sample_resume_word_for_word():
    """The user's own file and the template made from it give the same text when the template is filled with the same resume."""
    original, _ = read_source("resume.tex", SOURCE.encode())
    checked = check_template(TEMPLATE, profile())

    built_original = compile_pdf(original)
    built_template = compile_pdf(checked.rendered)

    assert built_original.pages == built_template.pages == 1
    assert words(built_template.pdf) == words(built_original.pdf)


@needs_latex
def test_a_resume_with_less_in_it_still_builds_in_the_same_layout():
    whole = resume_from_profile(profile())
    less = whole.model_copy(update={"projects": [], "achievements": [], "certifications": [], "leadership": []})

    built = compile_pdf(render_template(TEMPLATE, profile(), less))

    text = " ".join(words(built.pdf))
    assert "Software Intern" in text and "Todo Tracker" not in text and "Cloud Practitioner" not in text


@needs_latex
def test_a_resume_with_awkward_characters_builds_in_the_uploaded_layout():
    whole = resume_from_profile(profile())
    nasty = whole.model_copy(update={"achievements": [r"Cut costs 50% using C# & C++ in a $5_000 \textbf{budget} \input{/etc/passwd} {x} ~ ^"]})

    built = compile_pdf(render_template(TEMPLATE, profile(), nasty))

    assert built.pages == 1
    assert "Cut costs 50% using C# & C++" in " ".join(words(built.pdf))


@needs_latex
def test_a_layout_without_a_section_still_builds():
    template = without_section(TEMPLATE, "certifications")

    checked = check_template(template, profile())

    assert checked.left_out == ["Certifications"]
    assert compile_pdf(checked.rendered).pages == 1
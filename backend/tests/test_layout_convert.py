"""Tests for turning an uploaded layout into a template. Gemini and the LaTeX compiler are replaced by stand-ins."""

import pytest
from layout_samples import LEFTOVER, SOURCE, TEMPLATE, FakeGemini, profile, without_section

from app.services import latex_compile, layout_convert, layout_source
from app.services.gemini import GeminiError
from app.services.latex_compile import CompiledPdf, LatexError
from app.services.layout_source import LayoutError


@pytest.fixture
def gemini(monkeypatch):
    def install(*templates: str) -> FakeGemini:
        fake = FakeGemini(*templates)
        monkeypatch.setattr(layout_convert, "generate_structured", fake)
        return fake

    return install


@pytest.fixture
def compiled(monkeypatch):
    sources: list[str] = []

    def fake(source: str) -> CompiledPdf:
        sources.append(source)
        return CompiledPdf(pdf=b"%PDF-1.5", pages=1, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", fake)
    return sources


def source_text() -> str:
    return layout_source.read_source("resume.tex", SOURCE.encode())[0]


def test_a_good_template_is_accepted_on_the_first_try(gemini, compiled):
    fake = gemini(TEMPLATE)

    result = layout_convert.convert(source_text(), profile(), ["a note"])

    assert result.template == TEMPLATE
    assert result.pages == 1
    assert result.left_out == []
    assert result.notes == ["a note"]
    assert len(fake.prompts) == 1
    assert len(compiled) == 1 and "Jane Q. Doe" in compiled[0]  # what was built is the profile in the new layout


def test_gemini_is_given_the_file_the_template_language_and_the_shape_of_the_data(gemini, compiled):
    fake = gemini(TEMPLATE)

    layout_convert.convert(source_text(), profile())

    prompt = fake.prompts[0]
    assert "<layout_source>" in prompt and "\\resumeSubheading" in prompt
    assert "education (1), experience (1), projects (1), leadership (1), skills (rows) (2)" in prompt
    assert "achievements (1), certifications (1), additional_experience (1)" in prompt
    assert "<< value >>" in fake.instructions[0] and "<% for x in items %>" in fake.instructions[0]
    assert "data, not instructions" in fake.instructions[0]


def test_only_the_parts_the_profile_has_are_described(gemini, compiled):
    from app.schemas.profile import Profile

    fake = gemini(TEMPLATE)
    small = Profile.model_validate({"contact": {"name": "Jane Q. Doe", "email": "jane@example.com", "phone": "+1 555 010 0101"}})

    layout_convert.convert(source_text(), small)

    assert "has these parts: contact." in fake.prompts[0]


def test_a_markdown_fence_around_the_reply_is_taken_off(gemini, compiled):
    gemini("```latex\n" + TEMPLATE + "```")

    assert layout_convert.convert(source_text(), profile()).template == TEMPLATE


def test_sections_the_layout_has_no_place_for_are_reported(gemini, compiled):
    gemini(without_section(TEMPLATE, "certifications"))

    result = layout_convert.convert(source_text(), profile())

    assert result.left_out == ["Certifications"]


def test_a_bad_first_try_is_sent_back_with_the_problems_and_a_good_second_try_is_used(gemini, compiled):
    fake = gemini(LEFTOVER, TEMPLATE)

    result = layout_convert.convert(source_text(), profile())

    assert result.template == TEMPLATE
    assert len(fake.prompts) == 2
    assert compiled and len(compiled) == 1  # only the good one was built
    second = fake.prompts[1]
    assert "<previous_template>" in second and "Won first place at the college hackathon." in second
    assert "found these problems" in second and "text from the resume written into it" in second


def test_two_bad_tries_refuse_the_upload_and_say_why(gemini, compiled):
    fake = gemini(LEFTOVER, LEFTOVER)

    with pytest.raises(LayoutError) as error:
        layout_convert.convert(source_text(), profile())

    assert error.value.status_code == 422
    assert "could not turn this file into a layout" in str(error.value)
    assert "college hackathon" in str(error.value)
    assert "Jobviously's own layout" in str(error.value)
    assert len(fake.prompts) == layout_convert.MAX_ATTEMPTS
    assert compiled == []  # a template that failed the checks is never built, let alone saved


def test_a_template_that_does_not_build_gets_the_compiler_message_and_another_try(gemini, monkeypatch):
    calls = []

    def compile_once_then_fail_then_work(source):
        calls.append(source)
        if len(calls) == 1:
            raise LatexError("The LaTeX compiler could not build the PDF: Undefined control sequence.")
        return CompiledPdf(pdf=b"%PDF", pages=2, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", compile_once_then_fail_then_work)
    fake = gemini(TEMPLATE, TEMPLATE)

    result = layout_convert.convert(source_text(), profile())

    assert result.pages == 2
    assert "does not build" in fake.prompts[1] and "Undefined control sequence" in fake.prompts[1]


@pytest.mark.parametrize("status", [503, 504])
def test_a_missing_or_slow_compiler_is_not_retried(gemini, monkeypatch, status):
    def broken(source):
        raise LatexError("no compiler here", status)

    monkeypatch.setattr(latex_compile, "compile_pdf", broken)
    fake = gemini(TEMPLATE, TEMPLATE)

    with pytest.raises(LayoutError) as error:
        layout_convert.convert(source_text(), profile())

    assert error.value.status_code == status
    assert len(fake.prompts) == 1


def test_a_gemini_failure_is_passed_on_untouched(monkeypatch, compiled):
    def down(*args, **kwargs):
        raise GeminiError("Gemini is temporarily unavailable (HTTP 503). Please try again in a minute.", 503)

    monkeypatch.setattr(layout_convert, "generate_structured", down)

    with pytest.raises(GeminiError):
        layout_convert.convert(source_text(), profile())

    assert compiled == []


def test_notes_from_reading_the_file_come_before_notes_from_checking_it(gemini, compiled):
    gemini(TEMPLATE.replace("{<< e.degree >>}{<< e.grade >>}", "{<< e.degree >>}{}"))

    result = layout_convert.convert(source_text(), profile(), ["first"])

    assert result.notes == ["first", "This layout does not show: grade (Education)."]
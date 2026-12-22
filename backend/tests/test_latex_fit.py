"""Tests for fitting a resume onto one page by tightening its spacing.

The first group replaces the LaTeX compiler with a stand-in, so it needs no LaTeX. The last group builds real
PDFs and is skipped when Tectonic and pdflatex are both missing.
"""

import copy
import io
import re

import pdfplumber
import pytest
from layout_samples import PROFILE, TEMPLATE

from app.schemas.profile import Profile
from app.services import latex_compile, latex_fit, latex_render
from app.services.latex_compile import CompiledPdf, LatexError, find_engine, forbidden_command
from app.services.layout_check import resume_from_profile

needs_latex = pytest.mark.skipif(find_engine() is None, reason="Tectonic or pdflatex is not installed")

DOC = "\\documentclass[11pt,letterpaper]{article}\n\\usepackage{enumitem}\n\\begin{document}\nHello\n\\end{document}\n"


# --- the settings that are added ---


def test_level_zero_changes_nothing():
    assert latex_fit.tighten(DOC, 0) == DOC


def test_the_settings_go_just_before_begin_document_and_nothing_else_moves():
    tightened = latex_fit.tighten(DOC, 1)

    before, after = tightened.split("\\begin{document}")
    assert before.startswith(DOC.split("\\begin{document}")[0])
    assert after == DOC.split("\\begin{document}")[1]
    assert "Added by Jobviously" in before


def test_each_level_adds_a_little_more():
    one, two, three = (latex_fit.tighten(DOC, level) for level in (1, 2, 3))

    assert "\\linespread{0.97}" in one and "\\jvfit" not in one and "enumitem" in one
    assert "\\linespread{0.97}" in two and "\\jvgive{0.1in}" in two
    assert "\\linespread{0.94}" in three and "\\jvgive{0.2in}" in three and "\\jvgive{0.1in}" not in three


def test_margins_are_never_taken_below_the_floor():
    assert "-0.4in" in latex_fit.tighten(DOC, 2)  # every margin is measured against this floor


@pytest.mark.parametrize(("before", "after"), [("12pt", "11pt"), ("11pt", "10pt")])
def test_level_four_steps_the_font_size_down_once(before, after):
    source = DOC.replace("11pt", before)

    assert f"[{after}," in latex_fit.tighten(source, 4)
    assert f"[{before}," in latex_fit.tighten(source, 3)


@pytest.mark.parametrize("options", ["10pt,letterpaper", "letterpaper", "9pt", "a4paper,twocolumn"])
def test_level_four_never_goes_below_10pt_and_leaves_other_options_alone(options):
    source = DOC.replace("11pt,letterpaper", options)

    assert latex_fit.tighten(source, 4) == latex_fit.tighten(source, 3)


def test_a_document_class_without_options_is_left_alone():
    source = DOC.replace("[11pt,letterpaper]", "")

    assert latex_fit.tighten(source, 4) == latex_fit.tighten(source, 3)


def test_a_file_without_begin_document_is_returned_as_it_is():
    assert latex_fit.tighten("\\documentclass{article}", 3) == "\\documentclass{article}"


@pytest.mark.parametrize("level", range(1, latex_fit.MAX_LEVEL + 1))
def test_the_added_settings_pass_the_check_that_refuses_file_reading_commands(level):
    assert forbidden_command(latex_fit.tighten(DOC, level)) is None


def test_the_changes_of_every_level_are_named():
    assert set(latex_fit.CHANGES) == set(range(1, latex_fit.MAX_LEVEL + 1))
    assert latex_fit.CHANGES[4][-1] == "font"


# --- the loop, with a stand-in compiler ---


@pytest.fixture
def compiler(monkeypatch):
    """A stand-in compiler. Set `.pages` to a function of the source; `.sources` records every build."""

    class Fake:
        sources: list[str] = []
        pages = staticmethod(lambda source: 1)

    fake = Fake()
    fake.sources = []

    def compile_pdf(source: str) -> CompiledPdf:
        fake.sources.append(source)
        return CompiledPdf(pdf=b"%PDF-1.5", pages=fake.pages(source), engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", compile_pdf)
    monkeypatch.setattr(latex_fit, "extra_lines", lambda pdf: 3)
    return fake


def fits_from(marker: str):
    """A resume that is two pages until the settings contain `marker`."""
    return lambda source: 1 if marker in source else 2


def test_a_resume_that_already_fits_is_built_once_and_not_touched(compiler):
    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.pages == 1 and fitted.changes == [] and fitted.source == DOC and fitted.overflow_lines == 0
    assert compiler.sources == [DOC]


def test_the_first_level_that_fits_is_used_and_nothing_tighter_is_built(compiler):
    compiler.pages = fits_from("\\jvgive{0.1in}")  # fits once the margins are taken in

    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.pages == 1 and fitted.changes == ["lists", "lines", "margins"]
    assert len(compiler.sources) == 3  # as it is, level 1, level 2
    assert fitted.source == compiler.sources[-1] == latex_fit.tighten(DOC, 2)
    assert fitted.overflow_lines == 0


def test_a_small_spill_is_fixed_by_the_gentlest_level(compiler):
    compiler.pages = fits_from("\\linespread{0.97}")

    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.changes == ["lists", "lines"] and len(compiler.sources) == 2


def test_the_font_size_is_the_last_resort(compiler):
    compiler.pages = fits_from("[10pt,")

    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.pages == 1 and fitted.changes == ["lists", "lines", "margins", "font"]
    assert len(compiler.sources) == 5


def test_a_level_that_would_change_nothing_is_not_built_again(compiler):
    compiler.pages = lambda source: 2
    source = DOC.replace("11pt,letterpaper", "10pt,letterpaper")  # no font size to lower

    fitted = latex_fit.fit_to_one_page(source)

    assert len(compiler.sources) == 4  # as it is, and levels 1 to 3


def test_a_resume_that_cannot_fit_comes_back_tightest_with_the_lines_that_are_over(compiler):
    compiler.pages = lambda source: 2

    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.pages == 2 and fitted.overflow_lines == 3
    assert fitted.changes == ["lists", "lines", "margins", "font"]
    assert fitted.source == compiler.sources[-1]


def test_a_tightened_build_that_fails_keeps_the_best_version_so_far(compiler, monkeypatch):
    def compile_pdf(source: str) -> CompiledPdf:
        if "\\jvfit" in source:
            raise LatexError("Something in this layout cannot take the margin settings.")
        return CompiledPdf(pdf=b"%PDF", pages=2, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", compile_pdf)

    fitted = latex_fit.fit_to_one_page(DOC)

    assert fitted.changes == ["lists", "lines"] and fitted.pages == 2


@pytest.mark.parametrize("status", [422, 503, 504])
def test_a_source_that_does_not_build_at_all_is_an_error(monkeypatch, status):
    def broken(source: str):
        raise LatexError("no", status)

    monkeypatch.setattr(latex_compile, "compile_pdf", broken)

    with pytest.raises(LatexError) as error:
        latex_fit.fit_to_one_page(DOC)

    assert error.value.status_code == status


def test_build_does_no_fitting(compiler):
    compiler.pages = lambda source: 3

    built = latex_fit.build(DOC)

    assert built.pages == 3 and built.changes == [] and compiler.sources == [DOC]


def test_lines_on_a_pdf_that_cannot_be_read_count_as_none():
    assert latex_fit.extra_lines(b"not a pdf") == 0


# --- real builds ---

BULLET = "Designed and shipped a reporting service that processed millions of records every night and cut the time finance spent on manual reconciliation each week."


def with_extra_bullets(count: int) -> Profile:
    data = copy.deepcopy(PROFILE)
    data["experience"][0]["bullets"] += [{"id": f"x{i}", "text": f"{BULLET} Variant {i}."} for i in range(count)]
    return Profile.model_validate(data)


def source_for(template: str, profile: Profile) -> str:
    return latex_render.render_template(template, profile, resume_from_profile(profile))


def text_of(pdf: bytes) -> str:
    """The letters and digits of the PDF. Spaces and symbols are left out, because tighter spacing changes how they
    are drawn and read back. The order can differ too (two columns of a line may be read in another order)."""
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        return re.sub(r"[^A-Za-z0-9]", "", "".join(page.extract_text() or "" for page in document.pages))


def margins_in_inches(pdf: bytes) -> tuple[float, float, float]:
    """Left, right and top margin of the first page. The sides are read off the widest rule (the line under a
    section heading), which runs from one margin to the other."""
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        page = document.pages[0]
        rule = max(page.rects + page.lines, key=lambda shape: shape["x1"] - shape["x0"])
        return rule["x0"] / 72, (page.width - rule["x1"]) / 72, min(char["top"] for char in page.chars) / 72


# Each layout, and how many extra bullets make its sample resume spill a few lines onto a second page.
LAYOUTS = {"Jobviously's layout": latex_render.classic_template, "an uploaded layout": lambda: TEMPLATE}
SPILL = {"Jobviously's layout": 9, "an uploaded layout": 12}
TOO_LONG = {"Jobviously's layout": 30, "an uploaded layout": 40}


@needs_latex
@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_resume_that_spills_over_by_a_few_lines_is_fitted_in_either_layout(layout):
    source = source_for(LAYOUTS[layout](), with_extra_bullets(SPILL[layout]))
    assert latex_fit.build(source).pages == 2  # the test is only meaningful if it spills to begin with

    fitted = latex_fit.fit_to_one_page(source)

    assert fitted.pages == 1 and fitted.changes and fitted.overflow_lines == 0


@needs_latex
@pytest.mark.parametrize("layout", LAYOUTS)
def test_fitting_changes_the_spacing_and_never_a_word(layout):
    source = source_for(LAYOUTS[layout](), with_extra_bullets(SPILL[layout]))
    plain = latex_fit.build(source)

    fitted = latex_fit.fit_to_one_page(source)

    assert fitted.pages == 1 and plain.pages == 2
    assert sorted(text_of(fitted.pdf)) == sorted(text_of(plain.pdf))


@needs_latex
def test_a_resume_that_fits_is_left_exactly_as_it_was():
    source = source_for(latex_render.classic_template(), with_extra_bullets(0))

    fitted = latex_fit.fit_to_one_page(source)

    assert fitted.source == source and fitted.changes == [] and fitted.pages == 1


@needs_latex
def test_the_font_step_rescues_an_uploaded_layout_that_is_a_little_too_long():
    source = source_for(TEMPLATE, with_extra_bullets(17))

    fitted = latex_fit.fit_to_one_page(source)

    assert fitted.pages == 1 and fitted.changes[-1] == "font"
    assert re.search(r"\\documentclass\[[^\]]*\b10pt", fitted.source)


@needs_latex
@pytest.mark.parametrize("layout", LAYOUTS)
def test_a_resume_that_is_far_too_long_says_how_many_lines_are_over(layout):
    source = source_for(LAYOUTS[layout](), with_extra_bullets(TOO_LONG[layout]))

    fitted = latex_fit.fit_to_one_page(source)

    assert fitted.pages >= 2 and fitted.overflow_lines >= 10


@needs_latex
def test_margins_shrink_but_stop_at_the_floor():
    # The uploaded sample layout has 0.6 in side margins and 0.5 in top and bottom. The floor is 0.4 in.
    source = source_for(TEMPLATE, with_extra_bullets(14))
    plain = latex_fit.build(source)

    tight = latex_compile.compile_pdf(latex_fit.tighten(source, 3))
    left, right, top = margins_in_inches(tight.pdf)
    plain_left, plain_right, plain_top = margins_in_inches(plain.pdf)

    assert plain_left == pytest.approx(0.6, abs=0.02) and left == pytest.approx(0.4, abs=0.02)
    assert plain_right == pytest.approx(0.6, abs=0.05) and right >= 0.38
    # The text area starts 0.5 in down and may start at 0.4 in, so the top moves up by 0.1 in and no more.
    assert top == pytest.approx(plain_top - 0.1, abs=0.02)


@needs_latex
def test_a_layout_with_margins_already_below_the_floor_is_not_widened():
    narrow = TEMPLATE.replace("top=0.5in,bottom=0.5in,left=0.6in,right=0.6in", "top=0.3in,bottom=0.3in,left=0.3in,right=0.3in")
    source = source_for(narrow, with_extra_bullets(2))
    plain = latex_fit.build(source)

    tight = latex_compile.compile_pdf(latex_fit.tighten(source, 3))

    assert margins_in_inches(tight.pdf)[0] == pytest.approx(margins_in_inches(plain.pdf)[0], abs=0.02)
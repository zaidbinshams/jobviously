"""Tests that really build a PDF. They need Tectonic (or pdflatex) and are skipped without one."""

import pytest
from latex_samples import profile, resume

from app.services import latex_compile
from app.services.latex_compile import LatexError, compile_pdf, find_engine
from app.services.latex_render import render_classic

needs_latex = pytest.mark.skipif(find_engine() is None, reason="Tectonic or pdflatex is not installed")


@needs_latex
def test_the_classic_template_builds_a_one_page_pdf():
    built = compile_pdf(render_classic(profile(), resume()))

    assert built.pdf.startswith(b"%PDF")
    assert built.pages == 1


@needs_latex
def test_awkward_characters_do_not_break_the_build():
    built = compile_pdf(render_classic(profile(), resume()))  # the sample has %, &, $, #, _, braces, ~, ^, quotes and a link with % and #

    assert built.pages == 1


@needs_latex
def test_a_long_resume_reports_more_than_one_page():
    from latex_samples import bullet, entry

    many = [entry("x1", *[bullet(f"b{i}", f"Did task number {i} for the team, carefully and on time.") for i in range(120)])]

    assert compile_pdf(render_classic(profile(), resume(experience=many))).pages >= 2


@needs_latex
def test_broken_latex_gives_a_readable_error():
    with pytest.raises(LatexError) as error:
        compile_pdf("\\documentclass{article}\\begin{document}\\undefinedcommand\\end{document}")

    assert "could not build the PDF" in str(error.value)
    assert error.value.status_code == 422


@pytest.mark.parametrize(
    "danger",
    [
        r"\input{/etc/passwd}",
        r"\include{secret}",
        r"\openin5=/etc/passwd",
        r"\immediate\write18{ls}",
        r"\catcode`\|=0 |input{secret}",
        r"\^^5cinput{secret}",
    ],
)
def test_commands_that_read_files_or_run_programs_are_refused_before_building(danger):
    source = "\\documentclass{article}\\begin{document}" + danger + "\\end{document}"

    with pytest.raises(LatexError) as error:
        compile_pdf(source)  # refused before any LaTeX program runs

    assert error.value.status_code == 422
    assert "does not allow" in str(error.value)


def test_the_built_in_layout_and_escaped_text_never_trip_the_check():
    assert latex_compile._FORBIDDEN.search(render_classic(profile(), resume())) is None


def test_without_a_latex_program_the_error_says_what_to_install(monkeypatch):
    monkeypatch.setattr(latex_compile, "find_engine", lambda: None)

    with pytest.raises(LatexError) as error:
        compile_pdf("anything")

    assert error.value.status_code == 503
    assert "Tectonic" in str(error.value)


def test_tectonic_is_preferred_and_run_without_trust(monkeypatch, tmp_path):
    monkeypatch.setattr(latex_compile.shutil, "which", lambda name: f"/usr/bin/{name}")
    assert find_engine() == "tectonic"

    command = latex_compile._command("tectonic", tmp_path)
    assert command[:4] == ["tectonic", "-X", "compile", "--untrusted"]
    assert command[-1] == "resume.tex"


def test_pdflatex_is_the_fallback_and_never_allows_shell_escape(monkeypatch, tmp_path):
    monkeypatch.setattr(latex_compile.shutil, "which", lambda name: "/usr/bin/pdflatex" if name == "pdflatex" else None)
    assert find_engine() == "pdflatex"

    assert "-no-shell-escape" in latex_compile._command("pdflatex", tmp_path)


def test_a_build_that_takes_too_long_is_reported(monkeypatch):
    import subprocess

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="x", timeout=1)

    monkeypatch.setattr(latex_compile, "find_engine", lambda: "tectonic")
    monkeypatch.setattr(latex_compile.subprocess, "run", slow)

    with pytest.raises(LatexError) as error:
        compile_pdf("anything")

    assert error.value.status_code == 504
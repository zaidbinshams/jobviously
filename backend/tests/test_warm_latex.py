"""Tests for scripts/warm_latex.py, which Docker runs while the image is built."""

import pytest

from app.services import latex_compile
from scripts import warm_latex


def test_the_sample_resume_renders_in_jobviouslys_layout():
    source = warm_latex.sample_source()

    assert r"\documentclass" in source
    assert "Sample Person" in source
    # Every section is filled in, so every package the layout uses is needed.
    for text in ("Software Intern, Example Co", "Writer, Daily Blog", "Co-Lead, Coding Club", "Todo Tracker", "Won a hackathon"):
        assert text in source


def test_the_sample_source_passes_the_forbidden_command_check():
    assert latex_compile.forbidden_command(warm_latex.sample_source()) is None


def test_it_succeeds_when_the_engine_builds_one_page(monkeypatch, capsys):
    monkeypatch.setattr(latex_compile, "compile_pdf", lambda source: latex_compile.CompiledPdf(pdf=b"%PDF", pages=1, engine="tectonic"))

    assert warm_latex.main(["--require-engine", "tectonic"]) == 0
    assert "built a 1-page PDF" in capsys.readouterr().out


def test_it_fails_when_another_engine_was_used(monkeypatch, capsys):
    monkeypatch.setattr(latex_compile, "compile_pdf", lambda source: latex_compile.CompiledPdf(pdf=b"%PDF", pages=1, engine="pdflatex"))

    assert warm_latex.main(["--require-engine", "tectonic"]) == 1
    assert "expected tectonic but pdflatex was used" in capsys.readouterr().err


def test_it_fails_when_the_sample_is_longer_than_a_page(monkeypatch):
    monkeypatch.setattr(latex_compile, "compile_pdf", lambda source: latex_compile.CompiledPdf(pdf=b"%PDF", pages=2, engine="tectonic"))

    assert warm_latex.main([]) == 1


def test_it_fails_and_says_why_when_the_compiler_keeps_failing(monkeypatch, capsys):
    calls = []

    def broken(source):
        calls.append(1)
        raise latex_compile.LatexError("The LaTeX compiler could not build the PDF: no network")

    monkeypatch.setattr(latex_compile, "compile_pdf", broken)

    assert warm_latex.main(["--tries", "3"]) == 1
    assert len(calls) == 3
    assert "no network" in capsys.readouterr().err


def test_it_tries_again_after_a_timeout_and_then_succeeds(monkeypatch, capsys):
    calls = []

    def flaky(source):
        calls.append(1)
        if len(calls) == 1:
            raise latex_compile.LatexError("Building the PDF took too long. Please try again.")
        return latex_compile.CompiledPdf(pdf=b"%PDF", pages=1, engine="tectonic")

    monkeypatch.setattr(latex_compile, "compile_pdf", flaky)

    assert warm_latex.main(["--require-engine", "tectonic"]) == 0
    assert len(calls) == 2
    assert "try 1 of 3 failed" in capsys.readouterr().err


def test_it_gives_each_try_more_time_than_a_normal_request(monkeypatch):
    seen = []
    monkeypatch.setattr(latex_compile, "TIMEOUT_S", 120)
    monkeypatch.setattr(
        latex_compile, "compile_pdf", lambda source: seen.append(latex_compile.TIMEOUT_S) or latex_compile.CompiledPdf(pdf=b"%PDF", pages=1, engine="tectonic")
    )

    assert warm_latex.main([]) == 0
    assert seen == [600]


@pytest.mark.skipif(latex_compile.find_engine() is None, reason="no LaTeX engine installed")
def test_the_sample_really_builds_as_one_page_when_an_engine_is_installed():
    assert warm_latex.main([]) == 0
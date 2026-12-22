"""Tests for reading an uploaded .tex file. Plain code: no LaTeX and no AI needed."""

import pytest
from layout_samples import SOURCE

from app.services.layout_source import MAX_SOURCE_BYTES, LayoutError, read_source, remove_comments


def read(text: str, name: str = "resume.tex") -> tuple[str, list[str]]:
    return read_source(name, text.encode("utf-8"))


DOC = "\\documentclass{article}\n\\begin{document}\nHello\n\\end{document}\n"


def test_a_complete_file_is_accepted():
    source, notes = read_source("resume.tex", SOURCE.encode())

    assert source.startswith("\\documentclass")
    assert source.rstrip().endswith("\\end{document}")
    assert "\\resumeSubheading" in source


def test_comments_are_removed_but_a_trailing_one_leaves_a_lone_percent():
    source, _ = read(DOC.replace("Hello", "% a whole-line comment\nText %comment with \\input{x}\nCost: 5\\% and \\\\% real comment\nEnd"))

    assert "a whole-line comment" not in source
    assert "comment with" not in source
    assert "Text %\n" in source
    assert "Cost: 5\\% and \\\\%\n" in source  # \% is a real percent sign; after \\ a % starts a comment


def test_removing_comments_twice_changes_nothing():
    once = remove_comments(SOURCE)

    assert remove_comments(once) == once


def test_the_two_pdftex_only_lines_are_removed_and_the_user_is_told():
    source, notes = read_source("resume.tex", SOURCE.encode())

    assert "glyphtounicode" not in source and "pdfgentounicode" not in source
    assert len(notes) == 1 and "glyphtounicode" in notes[0] and "Tectonic" in notes[0]


def test_a_file_without_those_lines_gets_no_note():
    assert read(DOC)[1] == []


def test_anything_after_end_document_is_dropped():
    source, _ = read(DOC + "\\input{/etc/passwd}\n")

    assert "passwd" not in source


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("resume.pdf", DOC, "ends in .tex"),
        ("resume.tex", "", "empty"),
        ("resume.tex", "just some words", "complete LaTeX document"),
        ("resume.tex", "\\documentclass{article}\n% \\begin{document} \\end{document}", "complete LaTeX document"),
        ("resume.tex", DOC.replace("Hello", "\\input{other}"), "\\input"),
        ("resume.tex", DOC.replace("Hello", "\\immediate\\write18{ls}"), "does not allow"),
        ("resume.tex", DOC.replace("Hello", "\\openin5=/etc/passwd"), "\\openin"),
        ("resume.tex", DOC.replace("Hello", "\\^^5cinput{x}"), "does not allow"),
    ],
)
def test_files_that_cannot_be_a_layout_are_refused_with_the_reason(name, content, message):
    with pytest.raises(LayoutError) as error:
        read(content, name)

    assert message in str(error.value)
    assert error.value.status_code == 422


def test_a_file_that_is_too_big_is_refused():
    with pytest.raises(LayoutError) as error:
        read_source("resume.tex", b"x" * (MAX_SOURCE_BYTES + 1))

    assert error.value.status_code == 413


def test_a_file_that_is_not_utf8_is_refused():
    with pytest.raises(LayoutError) as error:
        read_source("resume.tex", DOC.encode("utf-8") + b"\xff\xfe")

    assert "UTF-8" in str(error.value)


def test_a_file_with_a_byte_order_mark_is_read():
    source, _ = read_source("resume.tex", b"\xef\xbb\xbf" + DOC.encode())

    assert source.startswith("\\documentclass")


def test_the_file_name_check_ignores_case():
    assert read(DOC, "My Resume.TEX")[0].startswith("\\documentclass")
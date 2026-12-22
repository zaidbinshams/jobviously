"""Reading an uploaded .tex file and tidying it before anything is done with it.

Plain code only. The file is checked for being a complete, single-file LaTeX document, its comments are
removed (they can hide commands from the checks and add nothing), two lines that only pdfTeX understands
are dropped, and anything that could read files or run programs is refused.
"""

import re

from app.services.latex_compile import forbidden_command

MAX_SOURCE_BYTES = 150_000


class LayoutError(Exception):
    """A problem with the uploaded layout, with a message that is safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


# Two lines that Jake Gutierrez's popular resume template (and many copies of it) start with. They only
# help pdfTeX copy text out of the PDF. Tectonic does not know \pdfgentounicode and stops with an error,
# and does not need either line, so they are removed. Nothing else is read from a file with \input.
_PDFTEX_ONLY = re.compile(
    r"^[ \t]*(?:\\input\{glyphtounicode\}|\\pdfgentounicode[ \t]*=[ \t]*1)[ \t]*%?[ \t]*$\n?",
    re.MULTILINE,
)


def _cut_comment(line: str) -> str:
    """The line with its comment replaced by a lone %. A % starts a comment unless an odd number of backslashes come right before it."""
    for i, char in enumerate(line):
        if char != "%":
            continue
        before = line[:i]
        if (len(before) - len(before.rstrip("\\"))) % 2 == 0:
            return before + "%"
    return line


def remove_comments(text: str) -> str:
    """Drop whole-line comments and shorten the others to a lone %, which keeps TeX's spacing the same."""
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("%"):
            continue
        lines.append(_cut_comment(line))
    return "\n".join(lines) + "\n"


def read_source(name: str, data: bytes) -> tuple[str, list[str]]:
    """The cleaned LaTeX source of an uploaded file, and notes about what was changed. Raises LayoutError."""
    if not name.lower().endswith(".tex"):
        raise LayoutError(
            "Upload the LaTeX source of your resume, a file that ends in .tex. A PDF cannot be turned into a layout."
        )
    if not data:
        raise LayoutError("That file is empty.")
    if len(data) > MAX_SOURCE_BYTES:
        raise LayoutError(f"That file is larger than {MAX_SOURCE_BYTES // 1000} KB. A resume is far smaller.", 413)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LayoutError("That file is not UTF-8 text. Save it as UTF-8 and upload it again.") from exc
    if "\x00" in text:
        raise LayoutError("That file is not text.")
    text = remove_comments(text)
    if not all(marker in text for marker in ("\\documentclass", "\\begin{document}", "\\end{document}")):
        raise LayoutError(
            "That does not look like a complete LaTeX document. It needs \\documentclass, \\begin{document} "
            "and \\end{document}. If your resume is split over several files, join them into one."
        )

    notes: list[str] = []
    text = text[: text.index("\\end{document}") + len("\\end{document}")].lstrip() + "\n"
    text, removed = _PDFTEX_ONLY.subn("", text)
    if removed:
        notes.append(
            "Removed \\input{glyphtounicode} and \\pdfgentounicode=1. They only help pdfTeX, "
            "and Jobviously builds the PDF with Tectonic, which does not need them."
        )
    command = forbidden_command(text)
    if command:
        raise LayoutError(
            f"Your file uses {command}, which Jobviously does not allow because it can read other files or run "
            "programs. If it is there to include another file, join that file into this one. Then upload it again."
        )
    return text, notes
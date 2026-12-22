"""Compiling LaTeX source into a PDF.

Tectonic is preferred: it is one small program that fetches the LaTeX packages it needs the first
time. If it is not installed but a regular TeX Live (`pdflatex`) is, that is used instead.
Input is treated as untrusted: shell escape is off and, with pdflatex, files outside the working
folder cannot be read or written.
"""

import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

logger = logging.getLogger("jobviously.latex")

TIMEOUT_S = 120  # the first run with Tectonic also downloads packages
INSTALL_HINT = (
    "PDF export needs Tectonic (or TeX Live) installed on the server. "
    "Tectonic installs from tectonic-typesetting.github.io/install.html"
)

# LaTeX commands that read or write files, run programs or change how the rest is read. The built-in
# layout never uses them and the text put into it is escaped, so they only show up in a template
# someone wrote by hand. Tectonic's own "untrusted" switch does not stop reading files by full path,
# so this check is a second lock; the server's own isolation (Docker, later) is the third.
_FORBIDDEN = re.compile(
    r"\\(?:input|include|includeonly|openin|openout|read|readline|write|newread|newwrite|immediate|"
    r"InputIfFileExists|IfFileExists|verbatiminput|lstinputlisting|includegraphics|includepdf|"
    r"catcode|csname|scantokens|directlua|pdfshellescape|special)(?![A-Za-z])|\^\^"
)

def forbidden_command(source: str) -> str | None:
    """The first command in `source` that Jobviously does not allow, or None."""
    found = _FORBIDDEN.search(source)
    return found.group(0) if found else None


class LatexError(Exception):
    """A compile problem, with a message that is safe to show the user."""

    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class CompiledPdf:
    pdf: bytes
    pages: int
    engine: str


def find_engine() -> str | None:
    for name in ("tectonic", "pdflatex"):
        if shutil.which(name):
            return name
    return None


def _command(engine: str, workdir: Path) -> list[str]:
    if engine == "tectonic":
        return ["tectonic", "-X", "compile", "--untrusted", "--outdir", str(workdir), "resume.tex"]
    return [
        "pdflatex",
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-no-shell-escape",
        f"-output-directory={workdir}",
        "resume.tex",
    ]


def _first_problem(engine: str, workdir: Path, output: str) -> str:
    """The first error LaTeX reported, in a line or two."""
    log = workdir / "resume.log"
    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else output
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("!") or line.startswith("error:"):
            detail = " ".join(part.strip() for part in lines[i : i + 2] if part.strip())
            return re.sub(r"\s+", " ", detail)[:300]
    return re.sub(r"\s+", " ", output.strip())[-300:] or "no details were given"


def page_count(pdf: bytes) -> int:
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        return len(document.pages)


def compile_pdf(source: str) -> CompiledPdf:
    """Compile LaTeX source to a PDF, or raise LatexError."""
    forbidden = forbidden_command(source)
    if forbidden:
        raise LatexError(
            f"The template uses {forbidden!r}, which Jobviously does not allow "
            "because it can read files or run programs."
        )
    engine = find_engine()
    if engine is None:
        raise LatexError(INSTALL_HINT, 503)
    with tempfile.TemporaryDirectory(prefix="jobviously-") as folder:
        workdir = Path(folder)
        (workdir / "resume.tex").write_text(source, encoding="utf-8")
        env = {**os.environ, "openin_any": "p", "openout_any": "p", "TECTONIC_UNTRUSTED_MODE": "1"}
        try:
            run = subprocess.run(
                _command(engine, workdir),
                cwd=workdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_S,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            raise LatexError("Building the PDF took too long. Please try again.", 504) from exc
        output = (run.stdout or "") + "\n" + (run.stderr or "")
        pdf_path = workdir / "resume.pdf"
        if run.returncode != 0 or not pdf_path.exists():
            problem = _first_problem(engine, workdir, output)
            logger.warning("LaTeX build failed with %s: %s", engine, problem)
            raise LatexError(f"The LaTeX compiler could not build the PDF: {problem}")
        pdf = pdf_path.read_bytes()
    return CompiledPdf(pdf=pdf, pages=page_count(pdf), engine=engine)
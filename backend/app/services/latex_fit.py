"""Fitting a resume onto one page by tightening its spacing, never by changing its words.

The PDF is built as it is. Only if it comes out longer than one page, Jobviously adds a few LaTeX settings
just before `\\begin{document}` and builds again, a little tighter each time, and stops at the first version
that fits on one page:

  1. list spacing set to zero and lines 3% closer together
  2. margins 0.1 in smaller
  3. margins up to 0.2 in smaller and lines 6% closer together
  4. one standard font size down (12pt to 11pt, 11pt to 10pt), if the layout names a size

Margins never go below 0.4 in, and the font never goes below 10pt. The same settings work for Jobviously's
layout and for a layout the user uploaded, because they only use standard LaTeX lengths and (when the layout
loads it) the `enumitem` package.

If even the tightest version is longer than one page, that version is returned together with how many lines
spill over, so the person knows how much to cut. Nothing is ever dropped or reworded here.
"""

import io
import logging
import re
from dataclasses import dataclass, field

import pdfplumber

from app.services import latex_compile

logger = logging.getLogger("jobviously.fit")

MAX_LEVEL = 4
MARGIN_FLOOR = "0.4in"

# What each level changes, in words the screen knows how to show.
CHANGES = {
    1: ["lists", "lines"],
    2: ["lists", "lines", "margins"],
    3: ["lists", "lines", "margins"],
    4: ["lists", "lines", "margins", "font"],
}

_BEGIN = "\\begin{document}"
_CLASS_OPTIONS = re.compile(r"(\\documentclass\[)([^\]]*)(\])")
_FONT_SIZE = re.compile(r"(?<![0-9])(12|11)pt(?![A-Za-z0-9])")


def _block(level: int) -> str:
    """The LaTeX added before \\begin{document} at this level (level 1 or more)."""
    lines = [
        "% Added by Jobviously to fit the resume on one page. Only spacing is changed, never the words.",
        "\\makeatletter",
        "\\@ifpackageloaded{enumitem}{\\setlist[itemize]{itemsep=0pt,topsep=0pt,parsep=0pt,partopsep=0pt}}{}",
        "\\makeatother",
        f"\\linespread{{{'0.94' if level >= 3 else '0.97'}}}",
    ]
    if level >= 2:
        step = "0.1in" if level == 2 else "0.2in"
        lines += [
            "\\newlength{\\jvfit}",
            # \jvgive{X}: keep the room that can be taken in \jvfit between 0 and X.
            "\\newcommand{\\jvgive}[1]{\\ifdim\\jvfit>#1\\setlength{\\jvfit}{#1}\\fi"
            "\\ifdim\\jvfit<0pt\\setlength{\\jvfit}{0pt}\\fi}",
            # Left, right, top and bottom in turn: how far each margin is above the floor, at most the step.
            f"\\setlength{{\\jvfit}}{{\\dimexpr1in+\\oddsidemargin-{MARGIN_FLOOR}\\relax}}\\jvgive{{{step}}}",
            "\\addtolength{\\oddsidemargin}{-\\jvfit}\\addtolength{\\textwidth}{\\jvfit}",
            f"\\setlength{{\\jvfit}}{{\\dimexpr\\paperwidth-\\textwidth-1in-\\oddsidemargin-{MARGIN_FLOOR}\\relax}}\\jvgive{{{step}}}",
            "\\addtolength{\\textwidth}{\\jvfit}",
            f"\\setlength{{\\jvfit}}{{\\dimexpr1in+\\topmargin+\\headheight+\\headsep-{MARGIN_FLOOR}\\relax}}\\jvgive{{{step}}}",
            "\\addtolength{\\topmargin}{-\\jvfit}\\addtolength{\\textheight}{\\jvfit}",
            f"\\setlength{{\\jvfit}}{{\\dimexpr\\paperheight-\\textheight-1in-\\topmargin-\\headheight-\\headsep-{MARGIN_FLOOR}\\relax}}\\jvgive{{{step}}}",
            "\\addtolength{\\textheight}{\\jvfit}",
        ]
    return "\n".join(lines) + "\n"


def _smaller_font(source: str) -> str:
    """The document class with its 12pt or 11pt option one size smaller, or the source unchanged."""

    def step(options: re.Match[str]) -> str:
        return _FONT_SIZE.sub(lambda size: "11pt" if size.group(1) == "12" else "10pt", options.group(2), count=1)

    match = _CLASS_OPTIONS.search(source)
    if match is None:
        return source
    return source[: match.start(2)] + step(match) + source[match.end(2) :]


def tighten(source: str, level: int) -> str:
    """The source with the settings of this level added. Level 0 is the source as it is."""
    if level <= 0 or _BEGIN not in source:
        return source
    if level >= 4:
        source = _smaller_font(source)
    at = source.index(_BEGIN)
    return source[:at] + _block(level) + source[at:]


def extra_lines(pdf: bytes) -> int:
    """How many lines of text are on the pages after the first. 0 if the PDF cannot be read."""
    try:
        with pdfplumber.open(io.BytesIO(pdf)) as document:
            return sum(len(page.extract_text_lines()) for page in document.pages[1:])
    except Exception:  # noqa: BLE001 - this number only helps the message; a PDF we cannot read just has none
        logger.warning("Could not count the lines after the first page", exc_info=True)
        return 0


@dataclass
class Fitted:
    source: str
    pdf: bytes
    pages: int
    engine: str
    changes: list[str] = field(default_factory=list)
    overflow_lines: int = 0  # lines after the first page, 0 when it fits (or could not be counted)


def build(source: str) -> Fitted:
    """Build the PDF as it is, with no fitting."""
    built = latex_compile.compile_pdf(source)
    return Fitted(source=source, pdf=built.pdf, pages=built.pages, engine=built.engine)


def fit_to_one_page(source: str) -> Fitted:
    """Build the PDF, and if it is longer than one page, tighten the spacing until it fits or nothing is left to tighten.

    Raises LatexError if the source as it is cannot be built. If a tightened version cannot be built, the best
    version so far is returned.
    """
    best = build(source)
    if best.pages <= 1:
        return best
    previous = source
    for level in range(1, MAX_LEVEL + 1):
        tightened = tighten(source, level)
        if tightened == previous:  # nothing new at this level, such as a layout with no font size to lower
            continue
        previous = tightened
        try:
            built = latex_compile.compile_pdf(tightened)
        except latex_compile.LatexError as exc:
            logger.warning("The build at fit level %d failed, keeping the best version so far: %s", level, exc)
            break
        best = Fitted(source=tightened, pdf=built.pdf, pages=built.pages, engine=built.engine, changes=CHANGES[level])
        logger.info("Fit level %d: %d page(s)", level, built.pages)
        if built.pages <= 1:
            return best
    best.overflow_lines = extra_lines(best.pdf)
    return best
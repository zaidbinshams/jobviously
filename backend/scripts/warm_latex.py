"""Build one small resume with the LaTeX compiler, so that Docker can store the packages it needs.

Tectonic downloads the LaTeX packages it uses the first time it needs them. Running this once while the
Docker image is built puts them in the image, so the first real PDF is fast and Jobviously's own layout
works even if the server cannot reach the internet later.

    python -m scripts.warm_latex                         build a PDF with whatever engine is installed
    python -m scripts.warm_latex --require-engine tectonic   fail unless Tectonic was the one that built it

The first Tectonic build downloads the packages, which can take longer than the normal time limit on a slow
connection, so this script allows more time and tries again a few times. Whatever Tectonic has already
downloaded is kept between tries, so each try gets further than the last.
"""

import argparse
import sys

from app.schemas.profile import Profile
from app.schemas.tailoring import TailoredResume
from app.services import latex_compile, latex_render

SAMPLE_PROFILE = {
    "contact": {
        "name": "Sample Person",
        "email": "sample@example.com",
        "phone": "+1 555 010 0101",
        "location": "Pune, India",
        "links": [{"label": "GitHub", "url": "https://github.com/sample"}],
    },
    "education": [
        {"id": "e1", "institution": "Example University", "degree": "B.Tech. in CSE", "start": "2023", "end": "2027", "grade": "CGPA: 8.5"}
    ],
    "certifications": [{"id": "c1", "name": "Cloud Basics", "issuer": "Example Academy", "date": "2025", "link": "https://example.com/c"}],
}


def _bullet(bullet_id: str, text: str) -> dict:
    return {"id": bullet_id, "text": text, "original": text, "changed": False, "reason": ""}


def _entry(entry_id: str, heading: str, meta: str, *bullets: dict) -> dict:
    return {"id": entry_id, "heading": heading, "meta": meta, "moved_from": None, "bullets": list(bullets)}


# Every section is filled in, so that every package Jobviously's own layout uses is needed at least once.
SAMPLE_RESUME = {
    "overview": "",
    "experience": [_entry("x1", "Software Intern, Example Co", "May 2025 – July 2025 · Remote", _bullet("b1", "Built things."))],
    "additional_experience": [_entry("a1", "Writer, Daily Blog", "2022 – Present", _bullet("b2", "Wrote articles."))],
    "leadership": [_entry("l1", "Co-Lead, Coding Club", "2024 – 2025", _bullet("b3", "Ran workshops."))],
    "projects": [_entry("p1", "Todo Tracker", "TypeScript, React", _bullet("b4", "Built a tracker."))],
    "skill_groups": [{"category": "Languages", "skills": ["Python", "C++"]}],
    "job_skills": ["Kubernetes"],
    "achievements": ["Won a hackathon"],
    "certifications": ["Cloud Basics"],
    "dropped": [],
    "warnings": [],
}


def sample_source() -> str:
    """The LaTeX source of the sample resume in Jobviously's own layout."""
    profile = Profile.model_validate(SAMPLE_PROFILE)
    resume = TailoredResume.model_validate(SAMPLE_RESUME)
    return latex_render.render_classic(profile, resume)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--require-engine", choices=["tectonic", "pdflatex"], help="fail if another engine built the PDF")
    parser.add_argument("--timeout", type=int, default=600, help="seconds allowed for each try (default 600)")
    parser.add_argument("--tries", type=int, default=3, help="how many times to try (default 3)")
    args = parser.parse_args(argv)

    source = sample_source()
    built = None
    normal_timeout = latex_compile.TIMEOUT_S
    latex_compile.TIMEOUT_S = args.timeout
    try:
        for attempt in range(1, args.tries + 1):
            try:
                built = latex_compile.compile_pdf(source)
                break
            except latex_compile.LatexError as exc:
                print(f"warm_latex: try {attempt} of {args.tries} failed: {exc}", file=sys.stderr, flush=True)
    finally:
        latex_compile.TIMEOUT_S = normal_timeout
    if built is None:
        print("warm_latex: could not build the sample resume", file=sys.stderr)
        return 1
    print(f"warm_latex: built a {built.pages}-page PDF ({len(built.pdf)} bytes) with {built.engine}")
    if args.require_engine and built.engine != args.require_engine:
        print(f"warm_latex: expected {args.require_engine} but {built.engine} was used", file=sys.stderr)
        return 1
    if built.pages != 1:
        print(f"warm_latex: the sample resume should be one page, not {built.pages}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
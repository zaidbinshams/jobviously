"""An invented profile and tailored resume shared by the LaTeX tests."""

from app.schemas.profile import Profile
from app.schemas.tailoring import TailoredResume

PROFILE = {
    "contact": {
        "name": "Jane Q. Doe",
        "email": "jane@example.com",
        "phone": "+1 555 010 0101",
        "location": "Pune, India",
        "links": [
            {"label": "GitHub", "url": "github.com/janedoe"},
            {"label": "Site", "url": "https://jane.dev/a%20b#top"},
        ],
    },
    "education": [
        {"id": "e1", "institution": "Example University", "degree": "B.Tech. in CSE", "start": "2023", "end": "June 2027", "grade": "CGPA: 8.5"}
    ],
    "experience": [
        {
            "id": "x1",
            "company": "Acme & Sons",
            "role": "Software Intern",
            "location": "Remote",
            "start": "May 2025",
            "end": "July 2025",
            "bullets": [{"id": "b1", "text": "Built things."}],
        }
    ],
    "additional_experience": [
        {"id": "a1", "company": "Daily Blog", "role": "Content Writer", "start": "Sep 2022", "end": "Present", "bullets": [{"id": "b3", "text": "Wrote articles."}]}
    ],
    "projects": [
        {
            "id": "p1",
            "name": "Todo Tracker",
            "tech": ["TypeScript", "React"],
            "links": [{"label": "GitHub", "url": "https://github.com/j/todo"}, {"label": "Live", "url": "javascript:alert(1)"}],
            "bullets": [{"id": "b2", "text": "Built a tracker."}],
        }
    ],
    "certifications": [{"id": "c1", "name": "Cloud Basics", "issuer": "Example Academy", "date": "2025", "link": "https://drive.example.com/cert-123"}],
}

NASTY = r"Cut costs by 50% using C# & C++ in a $5_000 \textbf{budget} \input{/etc/passwd} #1 ~ ^ {x} " + '"quoted"'


def bullet(bullet_id: str, text: str) -> dict:
    return {"id": bullet_id, "text": text, "original": text, "changed": False, "reason": ""}


def entry(entry_id: str, *bullets: dict, heading: str = "", meta: str = "") -> dict:
    return {"id": entry_id, "heading": heading, "meta": meta, "moved_from": None, "bullets": list(bullets)}


RESUME = {
    "overview": "",
    "experience": [entry("x1", bullet("b1", NASTY))],
    "additional_experience": [entry("a1", bullet("b3", "Wrote articles."))],
    "leadership": [],
    "projects": [entry("p1", bullet("b2", "Built a tracker – with “smart quotes”, 100% done."))],
    "skill_groups": [{"category": "Languages", "skills": ["Python", "C++"]}],
    "job_skills": ["Kubernetes"],
    "achievements": ["Won a hackathon & got 1st"],
    "certifications": ["Cloud Basics"],
    "dropped": [],
    "warnings": [],
}


def profile() -> Profile:
    return Profile.model_validate(PROFILE)


def resume(**changes) -> TailoredResume:
    return TailoredResume.model_validate({**RESUME, **changes})
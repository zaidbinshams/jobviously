"""Tests for turning resume text into a draft profile.

Gemini is replaced by canned drafts, so these tests are free and need no key.
The resume below is invented.
"""

import pytest
from pdf_helpers import make_pdf

from app.schemas.importing import PdfLink, PdfTextResult
from app.schemas.profile_draft import ProfileDraft
from app.services import job_file, profile_import
from app.services.gemini import GeminiError
from app.services.ocr import OcrResult
from app.services.profile_import import (
    build_prompt,
    find_unsupported,
    import_profile,
    to_profile,
)

RESUME_TEXT = """\
Jane Doe
janedoe.dev github.com/janedoe
jane@example.com +1 555 010 0101
Education
Example University, India | June 2027
B.Tech. in Computer Science CGPA: 8.5
Experience
Acme Corp | Software Intern Remote | May 2025 - July 2025
- Built the UI for a React Native application.
Projects
Todo Tracker | TypeScript, React | GitHub | Live
- Built a task tracking application using React and Express, with data stored
in IndexedDB and container-
ized using Docker.
Skills
Languages: Python, TypeScript
Leadership
Coding Club, Example University | Co-Lead Sep 2024 - Jun 2025
Certifications
Cloud Basics - Example Academy
Additional Experience
Daily Blog | Content Writer Remote | Sep 2022 - Present
"""

LINKS = [
    PdfLink(
        url="https://github.com/janedoe/todo",
        text="GitHub",
        line="Todo Tracker | TypeScript, React | GitHub | Live",
    ),
    PdfLink(
        url="https://todo.example.com",
        text="Live",
        line="Todo Tracker | TypeScript, React | GitHub | Live",
    ),
    PdfLink(
        url="https://drive.example.com/cert-123",
        text="Cloud Basics - Example Academy",
        line="Cloud Basics - Example Academy",
    ),
]


def make_draft(**sections) -> ProfileDraft:
    """A complete draft; pass only the sections you want to fill in."""
    data = {
        "contact": {
            "name": "",
            "email": "",
            "phone": "",
            "location": "",
            "links": [],
        },
        "education": [],
        "experience": [],
        "additional_experience": [],
        "leadership": [],
        "projects": [],
        "skill_groups": [],
        "achievements": [],
        "certifications": [],
    }
    data.update(sections)
    return ProfileDraft.model_validate(data)


def good_draft() -> ProfileDraft:
    return make_draft(
        contact={
            "name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "+1 555 010 0101",
            "location": "",
            "links": [
                {"label": "GitHub", "url": "https://github.com/janedoe"},
            ],
        },
        education=[
            {
                "institution": "Example University",
                "degree": "B.Tech. in Computer Science",
                "start": "",
                "end": "June 2027",
                "grade": "CGPA: 8.5",
            }
        ],
        experience=[
            {
                "company": "Acme Corp",
                "role": "Software Intern",
                "location": "Remote",
                "start": "May 2025",
                "end": "July 2025",
                "bullets": ["Built the UI for a React Native application."],
            }
        ],
        additional_experience=[
            {
                "company": "Daily Blog",
                "role": "Content Writer",
                "location": "Remote",
                "start": "Sep 2022",
                "end": "Present",
                "bullets": [],
            }
        ],
        leadership=[
            {
                "company": "Coding Club, Example University",
                "role": "Co-Lead",
                "location": "",
                "start": "Sep 2024",
                "end": "Jun 2025",
                "bullets": [],
            }
        ],
        projects=[
            {
                "name": "Todo Tracker",
                "tech": ["TypeScript", "React"],
                "links": [
                    {"label": "GitHub", "url": "https://github.com/janedoe/todo"},
                    {"label": "Live", "url": "https://todo.example.com"},
                ],
                "bullets": [
                    "Built a task tracking application using React and Express, "
                    "with data stored in IndexedDB and containerized using Docker."
                ],
            }
        ],
        skill_groups=[{"category": "Languages", "skills": ["Python", "TypeScript"]}],
        certifications=[
            {
                "name": "Cloud Basics",
                "issuer": "Example Academy",
                "date": "",
                "link": "https://drive.example.com/cert-123",
            }
        ],
    )


# --- conversion: ids, source tags and sections ---


def test_conversion_assigns_unique_ids_and_resume_source():
    profile = to_profile(good_draft())

    ids = [
        profile.education[0].id,
        profile.experience[0].id,
        profile.experience[0].bullets[0].id,
        profile.projects[0].id,
        profile.projects[0].bullets[0].id,
        profile.skill_groups[0].id,
        profile.skill_groups[0].skills[0].id,
        profile.certifications[0].id,
    ]
    assert len(set(ids)) == len(ids)
    assert profile.experience[0].source == "resume"
    assert profile.projects[0].bullets[0].source == "resume"


def test_sections_stay_separate():
    profile = to_profile(good_draft())
    assert [e.company for e in profile.experience] == ["Acme Corp"]
    assert [e.company for e in profile.additional_experience] == ["Daily Blog"]
    assert [e.role for e in profile.leadership] == ["Co-Lead"]
    assert [c.name for c in profile.certifications] == ["Cloud Basics"]


def test_certificate_link_is_kept():
    certificate = to_profile(good_draft()).certifications[0]
    assert certificate.link == "https://drive.example.com/cert-123"


def test_dates_keep_start_and_end_separate():
    job = to_profile(good_draft()).experience[0]
    assert (job.start, job.end) == ("May 2025", "July 2025")


def test_blank_bullets_skills_and_links_are_dropped():
    draft = make_draft(
        projects=[
            {
                "name": "P",
                "tech": ["", " React "],
                "links": [{"label": "GitHub", "url": "  "}],
                "bullets": ["  ", " Real bullet "],
            }
        ]
    )
    project = to_profile(draft).projects[0]
    assert project.tech == ["React"]
    assert project.links == []
    assert [b.text for b in project.bullets] == ["Real bullet"]


# --- verification: nothing invented ---


def test_faithful_draft_has_no_warnings():
    assert find_unsupported(good_draft(), RESUME_TEXT, LINKS) == []


def test_line_wrapped_hyphenated_bullet_is_not_a_false_alarm():
    # The resume splits "containerized" across two lines; the draft joins it.
    draft = good_draft()
    assert "containerized" in draft.projects[0].bullets[0]
    assert find_unsupported(draft, RESUME_TEXT, LINKS) == []


def test_invented_company_is_flagged():
    draft = good_draft()
    draft.experience[0].company = "Globex Industries"
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert any("Globex Industries" in w for w in warnings)


def test_invented_skill_is_flagged():
    draft = good_draft()
    draft.skill_groups[0].skills.append("Kubernetes")
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert warnings == ["Skill not found in your resume: Kubernetes"]


def test_short_skill_names_must_match_as_whole_words():
    # "go" and "r" appear inside longer words, so a plain substring check would
    # wrongly accept these invented skills.
    text = "Languages: Python, C++ and SQL. Worked on Google and React projects."
    draft = make_draft(
        skill_groups=[
            {"category": "Languages", "skills": ["Python", "C++", "SQL", "Go", "R"]}
        ]
    )
    assert find_unsupported(draft, text, []) == [
        "Skill not found in your resume: Go",
        "Skill not found in your resume: R",
    ]


def test_reworded_bullet_is_flagged():
    draft = good_draft()
    draft.experience[0].bullets = ["Led a team of 10 engineers."]
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert any("Led a team of 10 engineers" in w for w in warnings)


def test_invented_date_is_flagged():
    draft = good_draft()
    draft.experience[0].end = "December 2025"
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert any("December 2025" in w for w in warnings)


def test_hidden_link_from_the_pdf_is_accepted_and_an_invented_one_is_flagged():
    draft = good_draft()
    draft.projects[0].links[0].url = "https://github.com/someone-else/repo"
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert len(warnings) == 1
    assert "someone-else" in warnings[0]


def test_invented_certificate_link_is_flagged():
    draft = good_draft()
    draft.certifications[0].link = "https://example.com/made-up-certificate"
    warnings = find_unsupported(draft, RESUME_TEXT, LINKS)
    assert len(warnings) == 1
    assert "made-up-certificate" in warnings[0]


def test_visible_url_without_scheme_is_accepted_with_scheme_added():
    # The resume shows "github.com/janedoe"; the draft says "https://...".
    draft = good_draft()
    assert draft.contact.links[0].url == "https://github.com/janedoe"
    assert find_unsupported(draft, RESUME_TEXT, links=[]) == [
        "Project link (Todo Tracker) not found in your resume: "
        "https://github.com/janedoe/todo",
        "Project link (Todo Tracker) not found in your resume: "
        "https://todo.example.com",
        "Certification link not found in your resume: "
        "https://drive.example.com/cert-123",
    ]  # only the hidden links are unsupported once `links` is empty


# --- the Gemini call ---


def pdf_result(text=RESUME_TEXT, links=LINKS) -> PdfTextResult:
    return PdfTextResult(text=text, page_count=1, looks_scanned=False, links=links)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Replace generate_structured with one that records its input."""
    calls = []

    def fake(prompt, schema, **kwargs):
        calls.append({"prompt": prompt, "schema": schema, **kwargs})
        return good_draft()

    monkeypatch.setattr(profile_import, "generate_structured", fake)
    return calls


def test_prompt_contains_the_resume_and_the_hidden_links(fake_gemini):
    import_profile(pdf_result())
    call = fake_gemini[0]
    assert call["schema"] is ProfileDraft
    assert "Acme Corp" in call["prompt"]
    assert "https://github.com/janedoe/todo" in call["prompt"]
    assert "<resume_text>" in call["prompt"]
    assert call["temperature"] == 0.0
    assert "Copy, never invent" in call["system_instruction"]


def test_prompt_handles_a_resume_without_links():
    assert "(none)" in build_prompt("some text", [])


def test_import_returns_profile_and_no_warnings_for_a_faithful_draft(fake_gemini):
    result = import_profile(pdf_result())
    assert result.warnings == []
    assert result.profile.contact.name == "Jane Doe"
    assert result.profile.projects[0].links[0].label == "GitHub"


def test_import_surfaces_warnings_for_unsupported_content(monkeypatch):
    draft = good_draft()
    draft.skill_groups[0].skills.append("Kubernetes")
    monkeypatch.setattr(profile_import, "generate_structured", lambda *a, **k: draft)

    result = import_profile(pdf_result())
    assert result.warnings == ["Skill not found in your resume: Kubernetes"]
    # The suspect skill is still returned, so the user decides what to do.
    names = [s.name for s in result.profile.skill_groups[0].skills]
    assert "Kubernetes" in names


def test_an_empty_draft_warns_that_nothing_was_recognised(monkeypatch):
    monkeypatch.setattr(
        profile_import, "generate_structured", lambda *a, **k: make_draft()
    )
    result = import_profile(pdf_result(text="Not a resume. Just a shopping list."))
    assert result.warnings[0].startswith("No resume sections were recognised")


# --- the endpoint ---


# Long enough to count as real text (a PDF with under 50 characters is
# treated as a scan).
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

RESUMEISH_PDF_LINES = [
    "Jane Doe",
    "Software engineer with React and Python experience at Acme Corp.",
]


def upload(client, data, name="resume.pdf"):
    return client.post(
        "/api/profile/import", files={"file": (name, data, "application/pdf")}
    )


def test_endpoint_returns_a_draft_profile(client, monkeypatch):
    monkeypatch.setattr(
        profile_import, "generate_structured", lambda *a, **k: good_draft()
    )
    response = upload(client, make_pdf(RESUMEISH_PDF_LINES))

    assert response.status_code == 200
    body = response.json()
    assert body["profile"]["experience"][0]["company"] == "Acme Corp"
    assert body["profile"]["experience"][0]["source"] == "resume"
    # The fake draft mentions things this tiny PDF does not contain.
    assert any("Example University" in w for w in body["warnings"])


def test_endpoint_does_not_save_anything(client, monkeypatch):
    monkeypatch.setattr(
        profile_import, "generate_structured", lambda *a, **k: good_draft()
    )
    response = upload(client, make_pdf(RESUMEISH_PDF_LINES))
    assert response.status_code == 200  # the import really ran

    headers = {"X-Session-Id": "test-session-0001"}
    assert client.get("/api/profile", headers=headers).status_code == 404


@pytest.fixture
def no_picture_reading(monkeypatch):
    """Tesseract is 'not installed' and the AI finds no text, so a scan cannot be read."""
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: None)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", lambda data: None)
    monkeypatch.setattr(job_file.gemini, "transcribe", lambda *args, **kwargs: "NO_TEXT")


def test_endpoint_rejects_an_unreadable_scan_without_building_a_profile(client, monkeypatch, no_picture_reading):
    def must_not_run(*args, **kwargs):
        raise AssertionError("No profile should be built from a scan nothing could read")

    monkeypatch.setattr(profile_import, "generate_structured", must_not_run)
    response = upload(client, make_pdf([]))
    assert response.status_code == 422
    assert "clearer scan or photo" in response.json()["detail"]


def test_endpoint_builds_a_draft_from_a_scanned_pdf_and_says_it_was_read_by_ocr(client, monkeypatch):
    scan = OcrResult(RESUME_TEXT, confidence=94.0, words=120)
    monkeypatch.setattr(job_file.ocr, "read_pdf_file", lambda data: scan)
    monkeypatch.setattr(profile_import, "generate_structured", lambda *a, **k: good_draft())

    response = upload(client, make_pdf([]))

    assert response.status_code == 200
    body = response.json()
    assert body["read_by"] == "ocr"
    assert body["profile"]["experience"][0]["company"] == "Acme Corp"


def test_endpoint_sends_the_scanned_text_to_gemini_without_links(client, monkeypatch):
    scan = OcrResult(RESUME_TEXT, confidence=94.0, words=120)
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: scan)
    prompts = []

    def fake(prompt, schema, **kwargs):
        prompts.append(prompt)
        return good_draft()

    monkeypatch.setattr(profile_import, "generate_structured", fake)

    response = client.post("/api/profile/import", files={"file": ("cv.png", PNG, "image/png")})

    assert response.status_code == 200
    assert "Acme Corp" in prompts[0]
    assert "<hidden_links>\n(none)\n</hidden_links>" in prompts[0]


def test_a_text_pdf_import_says_it_was_read_as_text(client, monkeypatch):
    monkeypatch.setattr(profile_import, "generate_structured", lambda *a, **k: good_draft())

    response = upload(client, make_pdf(RESUMEISH_PDF_LINES))

    assert response.json()["read_by"] == "text"


def test_endpoint_rejects_a_non_pdf(client):
    response = upload(client, b"hello", name="notes.txt")
    assert response.status_code == 415


def test_endpoint_reports_gemini_failures_cleanly(client, monkeypatch):
    def rate_limited(*args, **kwargs):
        raise GeminiError("Gemini's free-tier rate limit was reached.", 429)

    monkeypatch.setattr(profile_import, "generate_structured", rate_limited)
    response = upload(client, make_pdf(RESUMEISH_PDF_LINES))
    assert response.status_code == 429
    assert "rate limit" in response.json()["detail"]
"""Tailoring must never put something on a resume that the profile does not say.

Gemini is replaced by plans that try to sneak things in. The profile is invented.
"""

import pytest

from app.schemas.profile import Profile
from app.schemas.tailoring import PlanBullet, PlanEntry, TailoringPlan
from app.services import tailoring
from app.services.rewording import check_rewording
from app.services.tailoring import build_resume

SESSION = {"X-Session-Id": "test-session-0001"}

PROFILE = {
    "experience": [
        {
            "id": "exp1",
            "company": "Acme Corp",
            "role": "Software Intern",
            "bullets": [
                {"id": "b1", "text": "Built the UI for a React Native application."},
                {"id": "b2", "text": "Wrote unit tests for the checkout screens."},
            ],
        }
    ],
    "projects": [
        {
            "id": "pro1",
            "name": "Todo Tracker",
            "tech": ["TypeScript", "React"],
            "bullets": [{"id": "b6", "text": "Built a task tracker using React and Express."}],
        }
    ],
}

# Each is a rewording of b1 that adds something the profile never said.
FABRICATIONS = [
    "Built the UI for a React Native application used by 10,000 customers.",
    "Built the UI for a React Native application on AWS.",
    "Built the UI for a React Native application, improving retention by 20%.",
    "Led the build of the UI for a React Native application with Kubernetes.",
    "Built the UI for a React Native application at Google.",
    "Built the UI for a React Native application, managing a team of five engineers and presenting to executives.",
]


def profile() -> Profile:
    return Profile.model_validate(PROFILE)


def plan_with(bullet_id: str, text: str, entry_id: str = "exp1", section: str = "experience") -> TailoringPlan:
    entry = PlanEntry(id=entry_id, bullets=[PlanBullet(id=bullet_id, text=text, reason="Sharper.")])
    data = {"overview": "", "experience": [], "additional_experience": [], "leadership": [], "projects": [],
            "skill_groups": [], "achievement_ids": [], "certification_ids": []}  # fmt: skip
    data[section] = [entry]
    return TailoringPlan.model_validate(data)


@pytest.mark.parametrize("fabricated", FABRICATIONS)
def test_a_fabricated_rewording_never_reaches_the_resume(fabricated):
    resume = build_resume(plan_with("b1", fabricated), profile())

    bullet = resume.experience[0].bullets[0]
    assert bullet.text == "Built the UI for a React Native application."
    assert (bullet.changed, bullet.reason) == (False, "")
    assert len(resume.rejected) == 1
    assert resume.rejected[0].proposed == fabricated
    assert resume.rejected[0].original == bullet.text
    assert resume.rejected[0].entry == "Software Intern, Acme Corp"
    assert resume.rejected[0].problems


@pytest.mark.parametrize("fabricated", FABRICATIONS)
def test_nothing_fabricated_appears_anywhere_in_the_saved_resume(fabricated):
    resume = build_resume(plan_with("b1", fabricated), profile())

    saved = resume.model_dump(exclude={"rejected"})
    text = str(saved)
    for invented in ("10,000", "AWS", "20%", "Kubernetes", "Google", "five engineers"):
        assert invented not in text


def test_a_good_rewording_is_kept_and_not_reported_as_rejected():
    resume = build_resume(plan_with("b1", "Engineered the UI for a React Native application."), profile())

    assert resume.experience[0].bullets[0].changed is True
    assert resume.rejected == []


def test_a_name_from_the_same_project_may_be_used_but_one_from_another_role_may_not():
    ok = build_resume(plan_with("b6", "Built a TypeScript task tracker using React and Express.", "pro1", "projects"), profile())
    assert ok.projects[0].bullets[0].changed is True

    # "Native" and "React" live in the internship, not in the Todo Tracker project's own text.
    bad = build_resume(plan_with("b6", "Built a task tracker using React Native and Express.", "pro1", "projects"), profile())
    assert bad.projects[0].bullets[0].changed is False
    assert "Native" in " ".join(bad.rejected[0].problems)


def test_every_bullet_on_a_resume_is_the_original_or_passes_the_check():
    plan = TailoringPlan.model_validate(
        {
            "overview": "",
            "experience": [
                {
                    "id": "exp1",
                    "bullets": [
                        {"id": "b1", "text": "Engineered the UI for a React Native application.", "reason": "Verb."},
                        {"id": "b2", "text": "Wrote 300 unit tests for the checkout screens.", "reason": "Detail."},
                    ],
                }
            ],
            "additional_experience": [],
            "leadership": [],
            "projects": [],
            "skill_groups": [],
            "achievement_ids": [],
            "certification_ids": [],
        }
    )
    resume = build_resume(plan, profile())

    for entry in resume.experience:
        for bullet in entry.bullets:
            assert bullet.text == bullet.original or check_rewording(bullet.original, bullet.text) == []
    assert [b.changed for b in resume.experience[0].bullets] == [True, False]


def test_the_api_returns_the_rejection_and_the_original(client, monkeypatch):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    job = client.post(
        "/api/jobs",
        json={"title": "Mobile Engineer", "company": "Acme", "text": "We need React Native and AWS skills for our mobile apps."},
        headers=SESSION,
    ).json()
    monkeypatch.setattr(tailoring, "generate_structured", lambda *a, **k: plan_with("b1", FABRICATIONS[1]))

    body = client.post(f"/api/jobs/{job['id']}/tailor", headers=SESSION).json()

    assert body["resume"]["experience"][0]["bullets"][0]["text"] == "Built the UI for a React Native application."
    assert body["resume"]["rejected"][0]["proposed"] == FABRICATIONS[1]
    assert "AWS" in " ".join(body["resume"]["rejected"][0]["problems"])


def test_a_result_saved_before_this_check_still_opens(client):
    """Results from the earlier version have no `rejected` list."""
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    job = client.post(
        "/api/jobs",
        json={"title": "Mobile Engineer", "company": "Acme", "text": "We need React Native skills for our mobile apps."},
        headers=SESSION,
    ).json()
    old = {
        "overview": "", "experience": [], "additional_experience": [], "leadership": [], "projects": [],
        "skill_groups": [], "job_skills": [], "achievements": [], "certifications": [], "dropped": [], "warnings": [],
    }  # fmt: skip
    import json

    from app.deps import get_conn
    from app.main import app

    connections = app.dependency_overrides[get_conn]()
    conn = next(connections)
    conn.execute(
        "INSERT INTO tailorings (id, job_id, created_at, data_json) VALUES (?, ?, ?, ?)",
        ("old000000001", job["id"], "2026-12-22T10:00:00+00:00", json.dumps(old)),
    )
    conn.commit()
    connections.close()

    response = client.get(f"/api/jobs/{job['id']}/tailoring", headers=SESSION)

    assert response.status_code == 200
    assert response.json()["resume"]["rejected"] == []
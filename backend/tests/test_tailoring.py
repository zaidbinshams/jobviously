"""Tests for tailoring a profile to a job.

Gemini is replaced by canned plans, so these tests are free and need no key. The profile is invented.
"""

import json

import pytest

from app.schemas.jobs import Job
from app.schemas.profile import Profile
from app.schemas.tailoring import PlanBullet, PlanEntry, PlanSkillGroup, TailoringPlan
from app.services import tailoring
from app.services.gemini import GeminiError
from app.services.tailoring import build_prompt, build_resume

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}

PROFILE = {
    "contact": {"name": "Jane Doe", "email": "jane@example.com", "phone": "+1 555 010 0101"},
    "education": [{"id": "edu1", "institution": "Example University", "degree": "B.Tech."}],
    "experience": [
        {
            "id": "exp1",
            "company": "Acme Corp",
            "role": "Software Intern",
            "location": "Remote",
            "start": "May 2025",
            "end": "July 2025",
            "bullets": [
                {"id": "b1", "text": "Built the UI for a React Native application."},
                {"id": "b2", "text": "Wrote unit tests for the checkout screens."},
            ],
        },
        {
            "id": "exp2",
            "company": "Beta Labs",
            "role": "QA Intern",
            "bullets": [{"id": "b3", "text": "Ran manual test passes before each release."}],
        },
    ],
    "additional_experience": [
        {
            "id": "add1",
            "company": "Daily Blog",
            "role": "Content Writer",
            "start": "Sep 2022",
            "end": "Present",
            "bullets": [{"id": "b4", "text": "Wrote weekly articles on technology."}],
        }
    ],
    "leadership": [
        {
            "id": "lead1",
            "company": "Coding Club",
            "role": "Co-Lead",
            "bullets": [{"id": "b5", "text": "Organised weekly workshops."}],
        }
    ],
    "projects": [
        {
            "id": "pro1",
            "name": "Todo Tracker",
            "tech": ["TypeScript", "React"],
            "bullets": [
                {"id": "b6", "text": "Built a task tracker using React and Express."},
                {"id": "b7", "text": "Containerised the app using Docker."},
            ],
        },
        {"id": "pro2", "name": "Chess Bot", "tech": ["Python"], "bullets": [{"id": "b8", "text": "Wrote a minimax chess engine."}]},
    ],
    "skill_groups": [
        {
            "id": "sg1",
            "category": "Languages",
            "skills": [{"id": "s1", "name": "Python"}, {"id": "s2", "name": "TypeScript"}, {"id": "s3", "name": "Java"}],
        },
        {"id": "sg2", "category": "Tools", "skills": [{"id": "s4", "name": "Docker"}]},
    ],
    "achievements": [{"id": "ach1", "text": "Won a hackathon."}, {"id": "ach2", "text": "Top 10 in a coding contest."}],
    "certifications": [{"id": "cer1", "name": "Cloud Basics"}, {"id": "cer2", "name": "SQL Essentials"}],
}

JOB_TEXT = "About the role: we build APIs.\n\nRequirements:\n- Python and FastAPI\n- Docker, Kubernetes\n"


def profile() -> Profile:
    return Profile.model_validate(PROFILE)


def entry(entry_id: str, *bullet_ids: str) -> PlanEntry:
    """A plan entry that keeps the given bullets unchanged (their text is filled in from PROFILE)."""
    texts = {b["id"]: b["text"] for key in ("experience", "additional_experience", "leadership", "projects") for e in PROFILE[key] for b in e["bullets"]}
    return PlanEntry(id=entry_id, bullets=[PlanBullet(id=b, text=texts[b], reason="") for b in bullet_ids])


def plan(**sections) -> TailoringPlan:
    data = {
        "overview": "Emphasised the backend work.",
        "experience": [],
        "additional_experience": [],
        "leadership": [],
        "projects": [],
        "skill_groups": [],
        "achievement_ids": [],
        "certification_ids": [],
    }
    data.update(sections)
    return TailoringPlan.model_validate(data)


def job() -> Job:
    return Job(id="job1", title="Backend Engineer", company="Acme", text=JOB_TEXT, created_at="2026-12-22T10:00:00Z", updated_at="2026-12-22T10:00:00Z")


# --- Building the resume from a plan ---


def test_keeps_what_the_plan_names_in_the_order_it_gives():
    resume = build_resume(plan(experience=[entry("exp2", "b3"), entry("exp1", "b2", "b1")], projects=[entry("pro2", "b8")]), profile())

    assert [e.heading for e in resume.experience] == ["QA Intern, Beta Labs", "Software Intern, Acme Corp"]
    assert [b.id for b in resume.experience[1].bullets] == ["b2", "b1"]
    assert resume.experience[1].meta == "May 2025 – July 2025 · Remote"
    assert [p.heading for p in resume.projects] == ["Chess Bot"]
    assert resume.projects[0].meta == "Python"


def test_headings_and_dates_come_from_the_profile_not_from_gemini():
    resume = build_resume(plan(experience=[entry("exp1", "b1")]), profile())

    assert resume.experience[0].heading == "Software Intern, Acme Corp"
    assert resume.experience[0].bullets[0].text == "Built the UI for a React Native application."


def test_an_unchanged_bullet_is_marked_unchanged():
    resume = build_resume(plan(experience=[entry("exp1", "b1")]), profile())

    bullet = resume.experience[0].bullets[0]
    assert (bullet.changed, bullet.reason, bullet.original) == (False, "", bullet.text)


def test_a_reworded_bullet_keeps_the_original_and_the_reason():
    reworded = PlanBullet(id="b6", text="Built a task tracker with React and Express.", reason="Matches the job's wording.")
    resume = build_resume(plan(projects=[PlanEntry(id="pro1", bullets=[reworded])]), profile())

    bullet = resume.projects[0].bullets[0]
    assert bullet.changed is True
    assert bullet.text == "Built a task tracker with React and Express."
    assert bullet.original == "Built a task tracker using React and Express."
    assert bullet.reason == "Matches the job's wording."


def test_extra_spaces_and_line_breaks_do_not_count_as_a_change():
    messy = PlanBullet(id="b1", text="  Built the UI for a\nReact Native   application. ", reason="Tidied.")
    resume = build_resume(plan(experience=[PlanEntry(id="exp1", bullets=[messy])]), profile())

    assert resume.experience[0].bullets[0].changed is False
    assert resume.experience[0].bullets[0].reason == ""


def test_an_empty_bullet_text_falls_back_to_the_original():
    blank = PlanBullet(id="b1", text="  ", reason="Shortened.")
    resume = build_resume(plan(experience=[PlanEntry(id="exp1", bullets=[blank])]), profile())

    assert resume.experience[0].bullets[0].text == "Built the UI for a React Native application."
    assert resume.experience[0].bullets[0].changed is False


def test_a_role_can_move_between_experience_and_additional_experience():
    resume = build_resume(plan(experience=[entry("add1", "b4")], additional_experience=[entry("exp2", "b3")]), profile())

    assert resume.experience[0].moved_from == "additional_experience"
    assert resume.additional_experience[0].moved_from == "experience"
    # Moving never touches the text.
    assert resume.experience[0].bullets[0].text == "Wrote weekly articles on technology."


def test_a_role_left_where_it_was_is_not_marked_as_moved():
    resume = build_resume(plan(experience=[entry("exp1", "b1")], additional_experience=[entry("add1", "b4")]), profile())

    assert resume.experience[0].moved_from is None
    assert resume.additional_experience[0].moved_from is None


def test_entries_in_a_different_order_than_the_profile_are_marked_reordered():
    resume = build_resume(plan(experience=[entry("exp2", "b3"), entry("exp1", "b1")]), profile())

    assert [e.reordered for e in resume.experience] == [True, True]


def test_entries_in_profile_order_are_not_marked_reordered():
    resume = build_resume(plan(experience=[entry("exp1", "b1"), entry("exp2", "b3")]), profile())

    assert [e.reordered for e in resume.experience] == [False, False]


def test_leaving_an_entry_out_does_not_mark_the_others_as_reordered():
    resume = build_resume(plan(projects=[entry("pro2", "b8")]), profile())

    assert resume.projects[0].reordered is False


def test_bullets_in_a_different_order_are_marked_reordered():
    resume = build_resume(plan(experience=[entry("exp1", "b2", "b1")]), profile())

    assert [b.reordered for b in resume.experience[0].bullets] == [True, True]


def test_dropping_a_bullet_does_not_mark_the_others_as_reordered():
    resume = build_resume(plan(experience=[entry("exp1", "b2")]), profile())

    assert resume.experience[0].bullets[0].reordered is False


def test_a_role_that_moved_lists_is_explained_by_moved_from_not_reordered():
    resume = build_resume(plan(experience=[entry("add1", "b4"), entry("exp1", "b1")]), profile())

    assert resume.experience[0].moved_from == "additional_experience"
    assert [e.reordered for e in resume.experience] == [False, False]


def test_a_role_named_twice_appears_once():
    resume = build_resume(plan(experience=[entry("exp1", "b1")], additional_experience=[entry("exp1", "b1")]), profile())

    assert len(resume.experience) == 1
    assert resume.additional_experience == []


def test_ids_that_are_not_in_the_profile_are_skipped_and_reported():
    wrong_bullet = PlanBullet(id="b99", text="Led a team of 40 engineers.", reason="")
    resume = build_resume(
        plan(
            experience=[entry("ghost", "b1"), PlanEntry(id="exp1", bullets=[wrong_bullet, *entry("exp1", "b1").bullets])],
            projects=[entry("exp1", "b1")],  # a role id in the wrong section
            skill_groups=[PlanSkillGroup(id="sg1", skill_ids=["s1", "s99"]), PlanSkillGroup(id="nope", skill_ids=[])],
            achievement_ids=["ach1", "ach99"],
            certification_ids=["cer99"],
        ),
        profile(),
    )

    assert [e.id for e in resume.experience] == ["exp1"]
    assert [b.id for b in resume.experience[0].bullets] == ["b1"]
    assert resume.projects == []
    assert resume.skill_groups[0].skills == ["Python"]
    assert resume.achievements == ["Won a hackathon."]
    assert resume.certifications == []
    assert len(resume.warnings) == 7
    assert all("not in your profile" in warning for warning in resume.warnings)
    assert "b99" in " ".join(resume.warnings)


def test_a_bullet_of_another_entry_is_not_accepted():
    stolen = PlanBullet(id="b3", text="Ran manual test passes before each release.", reason="")
    resume = build_resume(plan(experience=[PlanEntry(id="exp1", bullets=[stolen])]), profile())

    assert resume.experience[0].bullets == []
    assert len(resume.warnings) == 1


def test_skills_keep_the_plan_order_and_their_group():
    resume = build_resume(plan(skill_groups=[PlanSkillGroup(id="sg2", skill_ids=["s4"]), PlanSkillGroup(id="sg1", skill_ids=["s3", "s1"])]), profile())

    assert [(g.category, g.skills) for g in resume.skill_groups] == [("Tools", ["Docker"]), ("Languages", ["Java", "Python"])]


def test_an_empty_skill_group_is_not_shown():
    resume = build_resume(plan(skill_groups=[PlanSkillGroup(id="sg1", skill_ids=[])]), profile())

    assert resume.skill_groups == []


def test_everything_left_out_is_listed_as_dropped():
    resume = build_resume(
        plan(
            experience=[entry("exp1", "b1")],
            projects=[entry("pro1", "b6")],
            skill_groups=[PlanSkillGroup(id="sg1", skill_ids=["s1"])],
            achievement_ids=["ach1"],
            certification_ids=["cer1"],
        ),
        profile(),
    )

    labels = {(d.section, d.label) for d in resume.dropped}
    assert ("Experience", "Software Intern, Acme Corp: Wrote unit tests for the checkout screens.") in labels  # a dropped bullet
    assert ("Experience", "QA Intern, Beta Labs") in labels  # a dropped entry
    assert ("Additional experience", "Content Writer, Daily Blog") in labels
    assert ("Leadership", "Co-Lead, Coding Club") in labels
    assert ("Projects", "Chess Bot") in labels
    assert ("Projects", "Todo Tracker: Containerised the app using Docker.") in labels
    assert ("Skills", "Java (Languages)") in labels
    assert ("Skills", "Docker (Tools)") in labels
    assert ("Achievements", "Top 10 in a coding contest.") in labels
    assert ("Certifications", "SQL Essentials") in labels
    assert ("Experience", "Software Intern, Acme Corp") not in labels  # kept, so not dropped


def test_every_bullet_in_the_profile_is_either_kept_or_dropped():
    resume = build_resume(plan(experience=[entry("exp1", "b1")], projects=[entry("pro1", "b7")]), profile())

    kept = {b.original for section in (resume.experience, resume.projects) for e in section for b in e.bullets}
    dropped = {d.label.split(": ", 1)[1] for d in resume.dropped if ": " in d.label}
    originals = {b["text"] for key in ("experience", "additional_experience", "leadership", "projects") for e in PROFILE[key] for b in e["bullets"]}
    assert kept | dropped | {"Wrote weekly articles on technology.", "Organised weekly workshops.", "Ran manual test passes before each release.", "Wrote a minimax chess engine."} >= originals
    assert not kept & dropped


def test_skills_chosen_for_this_job_are_added_by_code_and_not_repeated():
    resume = build_resume(plan(), profile(), ["Kubernetes", "python"])

    assert resume.job_skills == ["Kubernetes"]  # Python is already in the profile


# --- The prompt ---


def test_the_prompt_has_the_job_and_the_ids_but_no_contact_details():
    prompt = build_prompt(profile(), job())

    assert "Backend Engineer at Acme" in prompt
    assert "Python and FastAPI" in prompt
    for ref in ("exp1", "b1", "sg1", "s1", "ach1", "cer1", "pro1", "add1", "lead1"):
        assert f'"{ref}"' in prompt
    assert "jane@example.com" not in prompt
    assert "+1 555" not in prompt
    assert "Example University" not in prompt
    assert '"source"' not in prompt


def test_the_prompt_is_valid_json_between_the_profile_tags():
    prompt = build_prompt(profile(), job())

    body = prompt.split("<profile>\n", 1)[1].split("\n</profile>", 1)[0]
    assert json.loads(body)["experience"][0]["id"] == "exp1"


def test_the_instructions_forbid_inventing():
    text = tailoring.SYSTEM_INSTRUCTION
    assert "Never invent" in text
    assert "only by the ids" in text.replace("\n", " ")


# --- Asking Gemini ---


def test_tailor_sends_the_prompt_and_builds_the_resume(monkeypatch):
    seen = {}

    def fake(prompt, schema, **kwargs):
        seen.update(prompt=prompt, schema=schema, system=kwargs.get("system_instruction"))
        return plan(experience=[entry("exp1", "b1")])

    monkeypatch.setattr(tailoring, "generate_structured", fake)

    resume = tailoring.tailor(profile(), job(), ["Kubernetes"])

    assert seen["schema"] is TailoringPlan
    assert seen["system"] == tailoring.SYSTEM_INSTRUCTION
    assert "Python and FastAPI" in seen["prompt"]
    assert resume.experience[0].id == "exp1"
    assert resume.job_skills == ["Kubernetes"]


def test_a_plan_that_picks_nothing_usable_is_an_error(monkeypatch):
    monkeypatch.setattr(tailoring, "generate_structured", lambda *a, **k: plan(experience=[entry("ghost", "b1")]))

    with pytest.raises(GeminiError) as error:
        tailoring.tailor(profile(), job())

    assert error.value.status_code == 502


def test_an_empty_profile_can_be_tailored_without_error(monkeypatch):
    monkeypatch.setattr(tailoring, "generate_structured", lambda *a, **k: plan())

    resume = tailoring.tailor(Profile(), job())

    assert resume.experience == [] and resume.dropped == []


# --- The API ---

DESCRIPTION = JOB_TEXT + "Nice to have:\n- Terraform\n"


def save_profile(client, headers=SESSION):
    assert client.put("/api/profile", json=PROFILE, headers=headers).status_code == 200


def save_job(client, headers=SESSION):
    response = client.post("/api/jobs", json={"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def fake_gemini(monkeypatch):
    """Replace Gemini with a canned plan. `calls` records every prompt it was sent."""
    calls: list[str] = []

    def fake(prompt, schema, **kwargs):
        calls.append(prompt)
        return plan(experience=[entry("exp1", "b1")], skill_groups=[PlanSkillGroup(id="sg1", skill_ids=["s1"])])

    monkeypatch.setattr(tailoring, "generate_structured", fake)
    return calls


def test_tailoring_a_job_saves_and_returns_the_result(client, fake_gemini):
    save_profile(client)
    job_id = save_job(client)

    response = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION)

    assert response.status_code == 201
    body = response.json()
    assert body["job_id"] == job_id
    assert body["resume"]["experience"][0]["heading"] == "Software Intern, Acme Corp"
    assert body["resume"]["skill_groups"] == [{"category": "Languages", "skills": ["Python"]}]
    assert len(fake_gemini) == 1

    again = client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION)
    assert again.status_code == 200
    assert again.json() == body


def test_a_job_with_no_tailored_resume_says_so(client):
    save_profile(client)
    job_id = save_job(client)

    response = client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION)

    assert response.status_code == 404
    assert "no tailored resume" in response.json()["detail"]


def test_tailoring_again_makes_the_new_result_the_latest(client, fake_gemini, monkeypatch):
    save_profile(client)
    job_id = save_job(client)
    first = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()
    monkeypatch.setattr(tailoring, "generate_structured", lambda *a, **k: plan(experience=[entry("exp2", "b3")]))

    second = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()

    assert second["id"] != first["id"]
    latest = client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).json()
    assert latest["resume"]["experience"][0]["id"] == "exp2"


def test_skills_chosen_for_this_job_only_reach_the_result_but_not_the_profile(client, fake_gemini):
    save_profile(client)
    job_id = save_job(client)
    client.put(f"/api/jobs/{job_id}/skill-choice", json={"skill": "Kubernetes", "choice": "this_job"}, headers=SESSION)
    client.put(f"/api/jobs/{job_id}/skill-choice", json={"skill": "Terraform", "choice": "ignored"}, headers=SESSION)

    body = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()

    assert body["resume"]["job_skills"] == ["Kubernetes"]
    profile_skills = [s["name"] for g in client.get("/api/profile", headers=SESSION).json()["skill_groups"] for s in g["skills"]]
    assert "Kubernetes" not in profile_skills


def test_tailoring_needs_a_saved_profile(client, fake_gemini):
    job_id = save_job(client)

    response = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION)

    assert response.status_code == 409
    assert fake_gemini == []


def test_tailoring_an_unknown_job_is_404(client, fake_gemini):
    save_profile(client)

    assert client.post("/api/jobs/missing/tailor", headers=SESSION).status_code == 404
    assert client.get("/api/jobs/missing/tailoring", headers=SESSION).status_code == 404
    assert fake_gemini == []


def test_another_session_cannot_tailor_or_read_my_job(client, fake_gemini):
    save_profile(client)
    save_profile(client, OTHER_SESSION)
    job_id = save_job(client)
    client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION)

    assert client.post(f"/api/jobs/{job_id}/tailor", headers=OTHER_SESSION).status_code == 404
    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=OTHER_SESSION).status_code == 404
    assert len(fake_gemini) == 1


def test_deleting_the_job_removes_its_tailored_resume(client, fake_gemini):
    save_profile(client)
    job_id = save_job(client)
    client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION)

    client.delete(f"/api/jobs/{job_id}", headers=SESSION)

    from app.deps import get_conn
    from app.main import app

    connections = app.dependency_overrides[get_conn]()  # keep the generator alive: it closes the connection when it ends
    conn = next(connections)
    (count,) = conn.execute("SELECT COUNT(*) FROM tailorings").fetchone()
    connections.close()
    assert count == 0


def test_a_gemini_failure_is_reported_and_keeps_the_old_result(client, fake_gemini, monkeypatch):
    save_profile(client)
    job_id = save_job(client)
    first = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION).json()

    def broken(*args, **kwargs):
        raise GeminiError("Gemini is temporarily unavailable (HTTP 503). Please try again in a minute.", 503)

    monkeypatch.setattr(tailoring, "generate_structured", broken)
    response = client.post(f"/api/jobs/{job_id}/tailor", headers=SESSION)

    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]
    assert client.get(f"/api/jobs/{job_id}/tailoring", headers=SESSION).json()["id"] == first["id"]


def test_the_tailor_call_needs_a_session_header(client):
    assert client.post("/api/jobs/anything/tailor").status_code == 422
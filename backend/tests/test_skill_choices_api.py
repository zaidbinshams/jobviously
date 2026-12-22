import pytest

from app.services.skills_vocab import SKILLS

SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}

DESCRIPTION = """About the role: we build APIs.

Requirements:
- Python and FastAPI
- Docker, Kubernetes

Nice to have:
- Terraform
"""

PROFILE = {
    "skill_groups": [
        {"category": "Languages", "skills": [{"name": "Python"}]},
        {"category": "Backend", "skills": [{"name": "FastAPI"}, {"name": "Docker"}]},
    ]
}


def save_job(client, headers=SESSION, text=DESCRIPTION):
    body = {"title": "Backend Engineer", "company": "Acme", "text": text}
    response = client.post("/api/jobs", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def setup(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    return save_job(client)


def choose(client, job_id, skill, choice, headers=SESSION):
    return client.put(f"/api/jobs/{job_id}/skill-choice", json={"skill": skill, "choice": choice}, headers=headers)


def add(client, job_id, skill, headers=SESSION):
    return client.post(f"/api/jobs/{job_id}/add-skill-to-profile", json={"skill": skill}, headers=headers)


def by_name(analysis):
    return {k["name"]: k for k in analysis["keywords"]}


# --- for this job only / ignore ----------------------------------------------


def test_a_skill_added_for_this_job_counts_as_covered(client):
    job_id = setup(client)
    before = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()

    response = choose(client, job_id, "Kubernetes", "this_job")

    assert response.status_code == 200
    after = response.json()
    assert by_name(after)["Kubernetes"]["choice"] == "this_job"
    assert by_name(after)["Kubernetes"]["in_profile"] is False  # the profile itself is not changed
    assert after["matched_count"] == before["matched_count"] + 1
    # Kubernetes is required (weight 2): 8 of 9 instead of 6 of 9.
    assert (before["score"], after["score"]) == (round(100 * 6 / 9), round(100 * 8 / 9))


def test_an_ignored_skill_stays_uncovered_so_the_score_does_not_improve(client):
    job_id = setup(client)
    before = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()

    after = choose(client, job_id, "Kubernetes", "ignored").json()

    assert by_name(after)["Kubernetes"]["choice"] == "ignored"
    assert after["score"] == before["score"]
    assert after["matched_count"] == before["matched_count"]


def test_a_decision_is_remembered_and_can_be_changed_or_undone(client):
    job_id = setup(client)

    choose(client, job_id, "Kubernetes", "this_job")
    remembered = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()
    assert by_name(remembered)["Kubernetes"]["choice"] == "this_job"

    changed = choose(client, job_id, "Kubernetes", "ignored").json()
    assert by_name(changed)["Kubernetes"]["choice"] == "ignored"

    undone = choose(client, job_id, "Kubernetes", None).json()
    assert by_name(undone)["Kubernetes"]["choice"] is None
    assert undone["matched_count"] == 3


def test_a_choice_belongs_to_one_job_only(client):
    job_id = setup(client)
    other_job = save_job(client)

    choose(client, job_id, "Kubernetes", "this_job")

    other = client.get(f"/api/jobs/{other_job}/analysis", headers=SESSION).json()
    assert by_name(other)["Kubernetes"]["choice"] is None


def test_a_skill_the_profile_already_shows_cannot_get_a_choice(client):
    job_id = setup(client)

    response = choose(client, job_id, "Python", "ignored")

    assert response.status_code == 422
    assert "already shows" in response.json()["detail"]


def test_only_skills_of_the_job_can_get_a_choice(client):
    job_id = setup(client)

    for skill in ("Haskell", "not a skill at all", "kubernetes"):
        response = choose(client, job_id, skill, "this_job")
        assert response.status_code == 422
        assert "not in this job description" in response.json()["detail"]


def test_a_choice_for_an_unknown_kind_of_decision_is_refused(client):
    job_id = setup(client)

    assert choose(client, job_id, "Kubernetes", "delete_everything").status_code == 422
    assert client.put(f"/api/jobs/{job_id}/skill-choice", json={"choice": "this_job"}, headers=SESSION).status_code == 422


def test_deleting_the_job_removes_its_choices(client):
    job_id = setup(client)
    choose(client, job_id, "Kubernetes", "this_job")
    client.delete(f"/api/jobs/{job_id}", headers=SESSION)

    # A job saved later (even with the same text) starts with no decisions.
    new_job = save_job(client)
    analysis = client.get(f"/api/jobs/{new_job}/analysis", headers=SESSION).json()
    assert by_name(analysis)["Kubernetes"]["choice"] is None


# --- add to the profile for good ---------------------------------------------


def test_adding_a_skill_puts_it_in_the_profile_tagged_as_added_by_the_user(client):
    job_id = setup(client)

    response = add(client, job_id, "Kubernetes")

    assert response.status_code == 200
    kubernetes = by_name(response.json())["Kubernetes"]
    assert kubernetes["in_profile"] is True
    assert kubernetes["evidence"] == ["Skills: Other skills"]
    profile = client.get("/api/profile", headers=SESSION).json()
    group = profile["skill_groups"][-1]
    assert group["category"] == "Other skills"
    assert group["source"] == "user_added"
    assert [(s["name"], s["source"]) for s in group["skills"]] == [("Kubernetes", "user_added")]


def test_adding_a_skill_changes_nothing_else_in_the_profile(client):
    job_id = setup(client)
    before = client.get("/api/profile", headers=SESSION).json()

    add(client, job_id, "Kubernetes")

    after = client.get("/api/profile", headers=SESSION).json()
    assert after["skill_groups"][:-1] == before["skill_groups"]
    assert {k: v for k, v in after.items() if k != "skill_groups"} == {k: v for k, v in before.items() if k != "skill_groups"}


def test_added_skills_share_one_group_and_adding_twice_does_not_repeat(client):
    job_id = setup(client)

    add(client, job_id, "Kubernetes")
    add(client, job_id, "Kubernetes")
    add(client, job_id, "Terraform")

    groups = client.get("/api/profile", headers=SESSION).json()["skill_groups"]
    other = [g for g in groups if g["category"] == "Other skills"]
    assert len(other) == 1
    assert [s["name"] for s in other[0]["skills"]] == ["Kubernetes", "Terraform"]


def test_adding_a_skill_raises_the_score_and_forgets_a_choice_for_this_job(client):
    job_id = setup(client)
    choose(client, job_id, "Kubernetes", "ignored")

    after = add(client, job_id, "Kubernetes").json()

    assert after["score"] == round(100 * 8 / 9)
    assert by_name(after)["Kubernetes"]["choice"] is None


def test_adding_a_skill_that_is_already_in_the_profile_changes_nothing(client):
    job_id = setup(client)
    before = client.get("/api/profile", headers=SESSION).json()

    response = add(client, job_id, "Python")

    assert response.status_code == 200
    assert client.get("/api/profile", headers=SESSION).json() == before


def test_only_skills_of_the_job_can_be_added_to_the_profile(client):
    job_id = setup(client)
    before = client.get("/api/profile", headers=SESSION).json()

    response = add(client, job_id, "Haskell")

    assert response.status_code == 422
    assert client.get("/api/profile", headers=SESSION).json() == before


@pytest.mark.parametrize("name", sorted(SKILLS))
def test_every_skill_in_the_vocabulary_is_found_again_once_it_is_added(client, name):
    # If a name could not be read back from the profile, adding it would appear to do nothing.
    client.put("/api/profile", json={}, headers=SESSION)
    job_id = save_job(client, text=f"Requirements:\n- {name}, Python and SQL experience", headers=SESSION)
    analysis = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()
    if name not in by_name(analysis):
        pytest.skip("this skill is only recognised in some sentences")

    after = add(client, job_id, name).json()

    assert by_name(after)[name]["in_profile"] is True


# --- who may do this ---------------------------------------------------------


def test_choices_need_a_saved_profile(client):
    job_id = save_job(client)

    assert choose(client, job_id, "Kubernetes", "this_job").status_code == 409
    assert add(client, job_id, "Kubernetes").status_code == 409


def test_another_session_cannot_decide_for_my_job(client):
    job_id = setup(client)
    client.put("/api/profile", json=PROFILE, headers=OTHER_SESSION)

    assert choose(client, job_id, "Kubernetes", "this_job", headers=OTHER_SESSION).status_code == 404
    assert add(client, job_id, "Kubernetes", headers=OTHER_SESSION).status_code == 404
    mine = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()
    assert by_name(mine)["Kubernetes"]["choice"] is None


def test_a_session_header_is_required(client):
    job_id = setup(client)

    assert client.put(f"/api/jobs/{job_id}/skill-choice", json={"skill": "Kubernetes", "choice": None}).status_code == 422
    assert client.post(f"/api/jobs/{job_id}/add-skill-to-profile", json={"skill": "Kubernetes"}).status_code == 422
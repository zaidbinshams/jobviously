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


def test_analysis_compares_the_saved_profile_with_the_job(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    job_id = save_job(client)

    response = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION)

    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == job_id
    # Required: Python, FastAPI, Docker found, Kubernetes missing (6 of 8); preferred Terraform missing (0 of 1).
    assert body["score"] == round(100 * 6 / 9)
    assert (body["matched_count"], body["total_count"]) == (3, 5)
    by_name = {k["name"]: k for k in body["keywords"]}
    assert by_name["Python"] == {
        "name": "Python",
        "importance": "required",
        "mentions": 1,
        "in_profile": True,
        "evidence": ["Skills: Languages"],
        "choice": None,
    }
    assert by_name["Kubernetes"]["in_profile"] is False
    assert by_name["Terraform"]["importance"] == "preferred"


def test_analysis_needs_a_saved_profile(client):
    job_id = save_job(client)

    response = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION)

    assert response.status_code == 409
    assert "profile" in response.json()["detail"]


def test_analysis_of_an_unknown_job_is_404(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)

    response = client.get("/api/jobs/doesnotexist/analysis", headers=SESSION)

    assert response.status_code == 404


def test_another_session_cannot_analyze_the_job(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    client.put("/api/profile", json=PROFILE, headers=OTHER_SESSION)
    job_id = save_job(client)

    response = client.get(f"/api/jobs/{job_id}/analysis", headers=OTHER_SESSION)

    assert response.status_code == 404


def test_a_description_with_no_known_skills_has_no_score(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    job_id = save_job(client, text="A friendly team that likes cake and long walks together.")

    body = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()

    assert body["score"] is None
    assert body["keywords"] == []


def test_analysis_changes_when_the_profile_changes(client):
    client.put("/api/profile", json=PROFILE, headers=SESSION)
    job_id = save_job(client)
    before = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()["score"]

    more = {"skill_groups": PROFILE["skill_groups"] + [{"category": "Ops", "skills": [{"name": "Kubernetes"}]}]}
    client.put("/api/profile", json=more, headers=SESSION)
    after = client.get(f"/api/jobs/{job_id}/analysis", headers=SESSION).json()["score"]

    assert after > before
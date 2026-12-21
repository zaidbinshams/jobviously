SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}

DESCRIPTION = (
    "We are looking for a backend engineer with Python and FastAPI experience "
    "to build and maintain our APIs."
)


def job_body(**overrides):
    body = {"title": "Backend Engineer", "company": "Acme", "text": DESCRIPTION}
    body.update(overrides)
    return body


def create(client, headers=SESSION, **overrides):
    response = client.post("/api/jobs", json=job_body(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


# --- creating and reading ---------------------------------------------------


def test_create_returns_the_saved_job(client):
    job = create(client)

    assert len(job["id"]) == 12
    assert job["title"] == "Backend Engineer"
    assert job["company"] == "Acme"
    assert job["text"] == DESCRIPTION
    assert job["created_at"] and job["updated_at"]


def test_company_is_optional(client):
    body = {"title": "Backend Engineer", "text": DESCRIPTION}
    response = client.post("/api/jobs", json=body, headers=SESSION)

    assert response.status_code == 201
    assert response.json()["company"] == ""


def test_spacing_around_text_is_trimmed(client):
    job = create(client, title="  Backend Engineer  ", company=" Acme ", text=f"\n{DESCRIPTION}\n")

    assert job["title"] == "Backend Engineer"
    assert job["company"] == "Acme"
    assert job["text"] == DESCRIPTION


def test_get_returns_the_job_with_its_text(client):
    job = create(client)

    fetched = client.get(f"/api/jobs/{job['id']}", headers=SESSION)

    assert fetched.status_code == 200
    assert fetched.json() == job


def test_get_unknown_job_is_404(client):
    response = client.get("/api/jobs/doesnotexist", headers=SESSION)

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."


def test_list_is_newest_first_and_leaves_out_the_text(client):
    first = create(client, title="First")
    second = create(client, title="Second")

    listing = client.get("/api/jobs", headers=SESSION).json()

    assert [job["id"] for job in listing] == [second["id"], first["id"]]
    assert all("text" not in job for job in listing)


def test_list_is_empty_for_a_new_session(client):
    assert client.get("/api/jobs", headers=SESSION).json() == []


# --- updating ---------------------------------------------------------------


def test_update_changes_the_fields_but_not_the_creation_time(client):
    job = create(client)

    response = client.put(
        f"/api/jobs/{job['id']}",
        json=job_body(title="Senior Backend Engineer", text=DESCRIPTION + " Remote."),
        headers=SESSION,
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == job["id"]
    assert updated["title"] == "Senior Backend Engineer"
    assert updated["text"].endswith("Remote.")
    assert updated["created_at"] == job["created_at"]
    assert updated["updated_at"] >= job["updated_at"]
    assert client.get(f"/api/jobs/{job['id']}", headers=SESSION).json() == updated


def test_update_unknown_job_is_404(client):
    response = client.put("/api/jobs/doesnotexist", json=job_body(), headers=SESSION)

    assert response.status_code == 404


# --- deleting ---------------------------------------------------------------


def test_delete_removes_the_job(client):
    job = create(client)

    assert client.delete(f"/api/jobs/{job['id']}", headers=SESSION).status_code == 204
    assert client.get(f"/api/jobs/{job['id']}", headers=SESSION).status_code == 404
    assert client.get("/api/jobs", headers=SESSION).json() == []


def test_delete_unknown_job_is_404(client):
    assert client.delete("/api/jobs/doesnotexist", headers=SESSION).status_code == 404


# --- sessions are separate --------------------------------------------------


def test_another_session_cannot_see_change_or_delete_a_job(client):
    job = create(client)
    url = f"/api/jobs/{job['id']}"

    assert client.get("/api/jobs", headers=OTHER_SESSION).json() == []
    assert client.get(url, headers=OTHER_SESSION).status_code == 404
    assert client.put(url, json=job_body(title="Hijacked"), headers=OTHER_SESSION).status_code == 404
    assert client.delete(url, headers=OTHER_SESSION).status_code == 404

    # Still there, and unchanged, for its owner.
    assert client.get(url, headers=SESSION).json() == job


def test_session_header_is_required(client):
    assert client.get("/api/jobs").status_code == 422
    assert client.post("/api/jobs", json=job_body()).status_code == 422


# --- validation -------------------------------------------------------------


def test_rejects_a_blank_title(client):
    for title in ("", "   "):
        response = client.post("/api/jobs", json=job_body(title=title), headers=SESSION)
        assert response.status_code == 422


def test_rejects_a_too_short_description(client):
    response = client.post("/api/jobs", json=job_body(text="Hiring a dev."), headers=SESSION)

    assert response.status_code == 422


def test_rejects_a_too_long_description(client):
    response = client.post("/api/jobs", json=job_body(text="x" * 20_001), headers=SESSION)

    assert response.status_code == 422


def test_accepts_a_description_at_the_limit(client):
    response = client.post("/api/jobs", json=job_body(text="x" * 20_000), headers=SESSION)

    assert response.status_code == 201


def test_rejects_unknown_fields(client):
    response = client.post("/api/jobs", json=job_body(salary="lots"), headers=SESSION)

    assert response.status_code == 422


# --- limit per session ------------------------------------------------------


def test_a_session_can_save_at_most_50_jobs(client):
    for number in range(50):
        create(client, title=f"Job {number}")

    response = client.post("/api/jobs", json=job_body(), headers=SESSION)

    assert response.status_code == 409
    assert "50" in response.json()["detail"]
    # The limit is per session: someone else can still save jobs.
    assert client.post("/api/jobs", json=job_body(), headers=OTHER_SESSION).status_code == 201
    # Deleting one makes room again.
    first = client.get("/api/jobs", headers=SESSION).json()[0]
    client.delete(f"/api/jobs/{first['id']}", headers=SESSION)
    assert client.post("/api/jobs", json=job_body(), headers=SESSION).status_code == 201
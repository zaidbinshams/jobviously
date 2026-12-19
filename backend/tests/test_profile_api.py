SESSION = {"X-Session-Id": "test-session-0001"}
OTHER_SESSION = {"X-Session-Id": "other-session-0002"}


def sample_profile():
    return {
        "contact": {"name": "Ada"},
        "projects": [
            {"name": "Demo", "tech": ["Python"], "bullets": [{"text": "Built X"}]}
        ],
    }


def test_get_returns_404_when_nothing_saved(client):
    response = client.get("/api/profile", headers=SESSION)
    assert response.status_code == 404


def test_put_then_get_round_trip(client):
    saved = client.put("/api/profile", json=sample_profile(), headers=SESSION)
    assert saved.status_code == 200

    fetched = client.get("/api/profile", headers=SESSION)
    assert fetched.status_code == 200
    assert fetched.json() == saved.json()
    assert fetched.json()["contact"]["name"] == "Ada"


def test_put_fills_in_ids_and_default_source(client):
    body = client.put("/api/profile", json=sample_profile(), headers=SESSION).json()
    bullet = body["projects"][0]["bullets"][0]
    assert len(bullet["id"]) == 8
    assert bullet["source"] == "resume"


def test_put_overwrites_previous_profile(client):
    client.put("/api/profile", json=sample_profile(), headers=SESSION)
    client.put("/api/profile", json={"contact": {"name": "Grace"}}, headers=SESSION)

    body = client.get("/api/profile", headers=SESSION).json()
    assert body["contact"]["name"] == "Grace"
    assert body["projects"] == []


def test_profiles_are_isolated_per_session(client):
    client.put("/api/profile", json=sample_profile(), headers=SESSION)
    response = client.get("/api/profile", headers=OTHER_SESSION)
    assert response.status_code == 404


def test_missing_session_header_is_rejected(client):
    assert client.get("/api/profile").status_code == 422


def test_malformed_session_header_is_rejected(client):
    response = client.get("/api/profile", headers={"X-Session-Id": "bad id!"})
    assert response.status_code == 422


def test_put_rejects_invalid_source(client):
    bad = {"projects": [{"name": "Demo", "source": "made_up"}]}
    response = client.put("/api/profile", json=bad, headers=SESSION)
    assert response.status_code == 422


def test_put_rejects_unknown_fields(client):
    response = client.put("/api/profile", json={"surprise": 1}, headers=SESSION)
    assert response.status_code == 422
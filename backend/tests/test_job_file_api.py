from pdf_helpers import make_pdf

URL = "/api/jobs/extract-text"
POSTING = "Backend Engineer at Acme. We use Python and FastAPI to build APIs."


def upload(client, name, data, kind="application/octet-stream"):
    return client.post(URL, files={"file": (name, data, kind)})


def test_a_text_file_comes_back_as_text(client):
    response = upload(client, "job.txt", POSTING.encode(), "text/plain")

    assert response.status_code == 200
    assert response.json() == {"text": POSTING}


def test_a_pdf_comes_back_as_text(client):
    pdf = make_pdf(["Backend Engineer", "We use Python and FastAPI to build the APIs for our customers."])

    response = upload(client, "posting.pdf", pdf, "application/pdf")

    assert response.status_code == 200
    assert "Python and FastAPI" in response.json()["text"]


def test_no_session_header_is_needed_and_nothing_is_saved(client):
    upload(client, "job.txt", POSTING.encode())

    assert client.get("/api/jobs", headers={"X-Session-Id": "test-session-0001"}).json() == []


def test_a_word_file_is_refused_with_advice(client):
    response = upload(client, "job.docx", b"PK\x03\x04 anything")

    assert response.status_code == 415
    assert "Word files" in response.json()["detail"]


def test_an_oversized_pdf_is_refused(client):
    big = b"%PDF-1.4\n" + b"x" * (5 * 1024 * 1024 + 10)

    response = upload(client, "posting.pdf", big, "application/pdf")

    assert response.status_code == 413


def test_an_empty_file_is_refused(client):
    assert upload(client, "job.txt", b"").status_code == 422


def test_a_missing_file_is_refused(client):
    assert client.post(URL).status_code == 422


def test_the_extract_route_does_not_get_mistaken_for_a_job_id(client):
    # POST /api/jobs/extract-text must not be read as an action on a job called "extract-text".
    headers = {"X-Session-Id": "test-session-0001"}

    assert client.get("/api/jobs/extract-text", headers=headers).status_code == 404
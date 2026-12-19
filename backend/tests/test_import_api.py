from pdf_helpers import make_pdf


def test_upload_pdf_returns_text(client):
    pdf = make_pdf(["Jane Doe", "Python and FastAPI developer with API experience"])
    response = client.post(
        "/api/profile/import/text",
        files={"file": ("resume.pdf", pdf, "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert "Jane Doe" in body["text"]
    assert body["page_count"] == 1
    assert body["looks_scanned"] is False


def test_upload_non_pdf_is_rejected(client):
    response = client.post(
        "/api/profile/import/text",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 415


def test_upload_without_file_is_rejected(client):
    response = client.post("/api/profile/import/text")
    assert response.status_code == 422
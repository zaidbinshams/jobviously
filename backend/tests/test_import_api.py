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


def test_upload_a_scanned_resume_picture_returns_ocr_text(client, monkeypatch):
    from app.services import job_file
    from app.services.ocr import OcrResult

    text = "Jane Doe\njane@example.com\nEducation\nExample University, B.Tech. in Computer Science"
    monkeypatch.setattr(job_file.ocr, "read_image_file", lambda data: OcrResult(text, 92.0, 14))

    response = client.post(
        "/api/profile/import/text",
        files={"file": ("cv.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["text"] == text
    assert body["read_by"] == "ocr"
    assert body["looks_scanned"] is False


def test_the_message_for_a_wrong_file_type_mentions_pictures(client):
    response = client.post(
        "/api/profile/import/text",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 415
    assert "PNG, JPEG or WebP" in response.json()["detail"]
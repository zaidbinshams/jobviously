"""Tests for refusing huge request bodies before they are read."""

import asyncio

from app.body_limit import BodyLimitMiddleware
from app.config import get_settings


def test_a_request_that_declares_a_huge_body_is_refused_with_413(client):
    too_big = get_settings().max_request_bytes + 1
    response = client.post(
        "/api/profile/import/text",
        content=b"x",
        headers={"Content-Length": str(too_big), "Content-Type": "application/pdf"},
    )

    assert response.status_code == 413
    assert "too large" in response.json()["detail"]


def test_a_normal_upload_still_works(client):
    from pdf_helpers import make_pdf

    pdf = make_pdf(["Jane Doe", "Python and FastAPI developer with API experience"])
    response = client.post("/api/profile/import/text", files={"file": ("cv.pdf", pdf, "application/pdf")})

    assert response.status_code == 200


def run_asgi(app, chunks, declared=None):
    """Send a request body in pieces straight to an ASGI app and return what it answered."""
    sent = []
    pending = list(chunks)

    async def receive():
        body = pending.pop(0) if pending else b""
        return {"type": "http.request", "body": body, "more_body": bool(pending)}

    async def send(message):
        sent.append(message)

    headers = [] if declared is None else [(b"content-length", str(declared).encode())]
    asyncio.run(app({"type": "http", "headers": headers}, receive, send))
    return sent


def test_a_streamed_body_with_no_declared_length_is_cut_off_when_it_grows_too_large():
    read = []

    async def endpoint(scope, receive, send):
        while True:
            message = await receive()
            read.append(len(message["body"]))
            if not message.get("more_body"):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    sent = run_asgi(BodyLimitMiddleware(endpoint, max_bytes=10), [b"123456", b"123456", b"123456"])

    assert sent[0]["status"] == 413
    assert read == [6]  # the second piece pushed it over, so the app never saw more


def test_a_streamed_body_within_the_limit_passes_through():
    async def endpoint(scope, receive, send):
        await receive()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    sent = run_asgi(BodyLimitMiddleware(endpoint, max_bytes=10), [b"12345"])

    assert sent[0]["status"] == 200


def test_a_chunked_upload_with_no_content_length_is_refused_in_the_real_app(client):
    def pieces():
        yield b'--b\r\nContent-Disposition: form-data; name="file"; filename="cv.pdf"\r\nContent-Type: application/pdf\r\n\r\n'
        for _ in range(8):
            yield b"x" * (1024 * 1024)
        yield b"\r\n--b--\r\n"

    response = client.post("/api/profile/import/text", content=pieces(), headers={"Content-Type": "multipart/form-data; boundary=b"})

    assert response.status_code == 413
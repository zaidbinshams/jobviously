# Jobviously

A web app that helps students and early-career job seekers apply faster.
Upload your resume once, paste a job description, and see exactly how you
match, then get a one-page resume tailored to that job, without inventing
anything that isn't in your profile.

> Status: work in progress. Built one milestone per commit.

## Planned features (Phase 1)
- Master profile extracted from a PDF resume (or a scan or photo of one), reviewable and editable
- Job description input and match analysis (keywords found vs. missing, score)
- Add missing skills or projects to your profile, or to a single application
- Tailored one-page resume (LaTeX source + PDF) with a diff of what changed and why
- Saved versions per job

## Stack
React + TypeScript (Vite), Python + FastAPI, SQLite, Gemini API,
Cloudflare Pages (frontend).

## Project layout
- `backend/`: FastAPI API
- `frontend/`: React app
- `docs/`: design notes

## Run with Docker
The easiest way to run everything, including the LaTeX compiler (Tectonic)
and OCR (Tesseract), without installing them on your machine.

1. Copy `.env.example` to `.env` and put your Gemini API key in it.
2. Run `docker compose up --build` from the repo root.
3. Open http://localhost:8080.

The first build is slow: it downloads Tectonic and pre-fetches the LaTeX
packages the built-in layout needs. After that, builds are cached.

- The app is served by nginx on port 8080, which also forwards `/api` to the
  backend. The backend is not published on its own port.
- Swagger docs: http://localhost:8080/docs
- Health check: http://localhost:8080/api/health
- Data (SQLite) lives in the `jobviously-data` Docker volume, so it survives
  restarts. `docker compose down -v` deletes it.
- Uploaded `.tex` layouts may need LaTeX packages that are not pre-fetched.
  Tectonic downloads those on first use, so the backend needs outbound HTTPS.
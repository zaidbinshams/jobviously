# Jobviously

Jobviously helps students and early-career job seekers apply faster. Upload your resume once, paste a job
description, see how you match, and get a one-page resume tailored to that job, **without inventing anything
that isn't in your profile**.

> **Live demo:** https://jobviously.pages.dev (to run your own copy, see [docs/deploy.md](docs/deploy.md)).
> The demo runs on free hosting: the first visit after a quiet period can take about a minute to wake up.

![Jobviously demo: importing a resume, matching it to a job and reviewing the tailored bullets](docs/demo.gif)

*Recorded with a fictional resume and job. Waiting times are shortened.*

## What it does

1. **Import your resume** as a PDF, or as a scan or photo (PNG, JPEG, WebP). Jobviously turns it into a
   structured master profile that you review and edit. Pictures are read with OCR first and with Gemini only when
   the OCR is unsure, and the app tells you to check every section when a picture was used.
2. **Add a job** by pasting the description or uploading a file. You land on its analysis: a match score and
   the keywords your profile has and lacks.
3. **Decide about each missing skill:** add it to your profile, use it for this job only, or ignore it.
4. **Tailor:** Gemini picks, orders and rewords entries from your profile for the job. It never adds new facts
   (see below).
5. **Get the resume:** a one-page PDF and its LaTeX source, a word-by-word diff of what changed and why, and
   saved versions per job. You can also upload your own LaTeX layout.
6. **Your data stays yours:** no accounts, a "Delete all my data" button, and a copy kept in your browser in case
   the server ever loses it.

## How it stays honest

"The model proposes, plain code verifies."

- Gemini returns **structured output** that is validated again by Pydantic. It refers to profile entries by id.
- Plain code checks everything: a reworded bullet may not add numbers, technologies or more than a few new
  words; anything that fails is rejected and reported, and the original bullet is kept (it is always shown next to
  the reworded one).
- When a resume is imported, every item the model returns must appear in the resume text, or it is flagged as
  "not found in your resume".
- Rendering, escaping and compiling the LaTeX are plain code too. Nothing the model writes is run as code.

## Stack

React + TypeScript (Vite) · Python + FastAPI (OpenAPI/Swagger docs) · SQLite · Gemini API (structured output) ·
Tesseract OCR · Tectonic (LaTeX) · Docker · Cloudflare Pages (frontend) · Render (backend).

## Run with Docker

The easiest way to run everything, including the LaTeX compiler and OCR, without installing them.

1. Copy `.env.example` to `.env` and put your Gemini API key in it (get one in
   [Google AI Studio](https://aistudio.google.com/)).
2. Run `docker compose up --build` from the repo root.
3. Open http://localhost:8080.

The first build is slow: it downloads Tectonic and pre-fetches the LaTeX packages the built-in layout needs.

- nginx serves the app on port 8080 and forwards `/api` to the backend. The backend has no port of its own.
- Swagger docs: http://localhost:8080/docs · Health check: http://localhost:8080/api/health
- Data (SQLite) lives in the `jobviously-data` volume. `docker compose down -v` deletes it.

## Run for development

You need Python 3.13, Node 24 and a Gemini key in `.env` (see above). For PDFs, install
[Tectonic](https://tectonic-typesetting.github.io/) (or `pdflatex` as a fallback); for scans and photos, install
Tesseract (`sudo apt install tesseract-ocr tesseract-ocr-eng` on Ubuntu).

```bash
# Backend, http://127.0.0.1:8000
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend, http://localhost:5173 (a second terminal)
cd frontend
npm install
npm run dev
```

The dev server forwards `/api` to the backend, so no CORS setup is needed.

### Tests and checks

```bash
cd backend && source .venv/bin/activate && python -m pytest -q
cd frontend && npx tsc -b && npx oxlint && npx vitest run && npm run build
```

Tests never call Gemini: it is replaced by canned answers. After changing the API, regenerate the API
description (a test fails if it is out of date):

```bash
cd backend && python -m scripts.export_openapi
```

## Deploy for free

The backend runs on Render's free tier and the frontend on Cloudflare Pages, with no card needed on either.
The step-by-step guide is in **[docs/deploy.md](docs/deploy.md)**.

## Privacy, limits and Google's free-tier terms

- There are no accounts. Data is tied to a random code kept in the browser and can be erased from the Privacy
  page. The live demo saves it in a [Turso](https://turso.tech) database until it is erased; your own copy of the
  app uses a local SQLite file unless you set up Turso. The browser also keeps a copy, restored automatically if
  the server loses the data.
- Jobviously sends resume and job text to Google's Gemini API. On the **free tier**, Google may use that content
  to improve its products, human reviewers may read it, and Google says not to send sensitive or personal
  information. Free-tier clients must not be offered in the EEA, Switzerland or the UK, and users must be 18 or
  over. The Privacy page says this too. If any of it rules you out, run your own copy with your own key.
- To protect a free demo: per-visitor hourly limits and a shared daily cap on Gemini use, at most a few heavy jobs
  at once, and a 6 MB request limit. All are settings (see `.env.example`).

## Project layout

- `backend/`: FastAPI app (`app/routers`, `app/services`, `app/schemas`), tests and Dockerfile
- `frontend/`: React app (`src/components`, `src/api`, `src/lib`) and nginx config
- `docs/`: `openapi.json` (generated API description), `deploy.md` and the demo recording
- `docker-compose.yml`: the whole app on one machine

## Roadmap

- Optional cover message drafts (off by default)
- Word (.docx) resume import

## License

Released under the [MIT License](LICENSE).
# Jobviously

A web app that helps students and early-career job seekers apply faster.
Upload your resume once, paste a job description, and see exactly how you
match, then get a one-page resume tailored to that job, without inventing
anything that isn't in your profile.

> Status: work in progress. Built one milestone per commit.

## Planned features (Phase 1)
- Master profile extracted from a PDF resume, reviewable and editable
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
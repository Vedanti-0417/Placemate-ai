# PlaceMate AI

AI-powered placement preparation platform: resume analyzer, RAG interview coach, mock-test tracker and automated reminders.

> JD CAP Winter School 2026 - Annexure A, Activity 1 (Full-Stack with AI integration)

## Problem Statement

Students prepare for placements using scattered tools: resumes get no structured feedback, notes can't be queried, and mock-test scores are not tracked. PlaceMate AI brings these into one place.

## Tech Stack

FastAPI - SQLAlchemy - SQLite/PostgreSQL - JWT + bcrypt - React (Day 2) - Chroma + LLM API (RAG) - n8n - Docker - GitHub Actions

## Run the Backend Locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # Windows: Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for interactive API docs.

## Run the Tests

```bash
cd backend
python -m pytest -v
```

## Project Structure

```text
backend/app/       FastAPI app (routers, models, schemas, security)
backend/tests/     pytest test cases
docs/              DB design, AI Usage Log
.github/workflows/ CI pipeline
```

## Progress

- [x] Day 1: setup, DB design, auth (register/login/me), 12 tests, CI
- [ ] Day 2: frontend + mock test tracker
- [ ] Day 3: resume analyzer
- [ ] Day 4: RAG interview coach
- [ ] Day 5: n8n reminders
- [ ] Day 6: tests, Docker, deployment
- [ ] Day 7: documentation, demo prep

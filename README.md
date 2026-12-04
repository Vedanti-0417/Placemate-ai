# PlaceMate AI

AI-powered placement preparation platform: resume analyzer, RAG interview coach,
mock-test tracker and automated reminders.

> JD CAP Winter School 2026 - Annexure A, Activity 1 (Full-Stack with AI integration)

## Problem statement
Students prepare for placements using scattered tools: resumes get no structured feedback,
notes can't be queried, and mock-test scores are not tracked. PlaceMate AI brings these into one place.

## Tech stack
FastAPI - SQLAlchemy - SQLite/PostgreSQL - JWT + bcrypt - React + Vite + Recharts - Chroma + LLM API (RAG) - n8n - Docker - GitHub Actions

## Run the backend locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit SECRET_KEY
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for interactive API docs.

## Run the frontend locally

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (backend must be running on port 8000).

## Run the tests
```bash
cd backend
pytest -v
```

## Project structure
```
backend/app/       FastAPI app (routers, models, schemas, security)
backend/tests/     pytest test cases
frontend/src/      React app (pages, components, API client)
docs/              DB design, AI Usage Log
.github/workflows/ CI pipeline
```

## Progress
- [x] Day 1: setup, DB design, auth (register/login/me), 12 tests, CI
- [x] Day 2: mock test tracker API (CRUD + summary), React frontend (login, register, dashboard, chart), 28 tests
- [ ] Day 3: resume analyzer
- [ ] Day 4: RAG interview coach
- [ ] Day 5: n8n reminders
- [ ] Day 6: tests, Docker, deployment
- [ ] Day 7: documentation, demo prep

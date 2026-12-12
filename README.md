# PlaceMate AI

AI-powered placement preparation platform: resume analyzer, RAG interview coach,
mock-test tracker and automated reminders.

## Live Demo

🌐 [Open PlaceMate AI](https://placemate-web-202o.onrender.com)

> JD CAP Winter School 2026 - Annexure A, Activity 1 (Full-Stack with AI integration)

## Problem statement
Students prepare for placements using scattered tools: resumes get no structured feedback,
notes can't be queried, and mock-test scores are not tracked. PlaceMate AI brings these into one place.

## Tech stack
FastAPI - SQLAlchemy - SQLite/PostgreSQL - JWT + bcrypt - React + Vite + Recharts - own RAG pipeline (chunking, embeddings, cosine/BM25 retrieval) + LLM API - n8n - Docker - GitHub Actions

## Run the backend locally

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # runtime + test tools (Docker uses requirements.txt only)
cp .env.example .env             # then edit SECRET_KEY
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for interactive API docs.

## AI configuration (optional)

By default the resume analyzer uses a built-in rule-based checker (no key needed).
To enable real AI review, edit `backend/.env`:

```
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-here
```
(or `LLM_PROVIDER=anthropic` with `ANTHROPIC_API_KEY`). Never commit your `.env`.
If the AI service fails, the app automatically falls back to the rule-based review.

For meaning-based search in the interview coach, also set `EMBEDDING_PROVIDER=gemini`.
Without it, the coach uses keyword (BM25) search, which needs no key.
Existing documents keep their old search mode: delete and re-upload them after changing this setting.

## Run the frontend locally

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (backend must be running on port 8000).

## Reminder automation (n8n)

Students can turn on daily/weekly progress emails from the dashboard. An n8n workflow
(`n8n/placemate-reminders.json`) asks the backend who is due, sends the emails and reports back.
The backend owns all the rules; n8n only schedules and delivers. Full guide: `docs/N8N_SETUP.md`.

## Run with Docker (one command)

```bash
cp .env.example .env        # fill in POSTGRES_PASSWORD and SECRET_KEY (see comments inside)
docker compose up --build
```
Open http://localhost:8080. This starts PostgreSQL, the API and the website (nginx).
Deploying to the internet: see `docs/DEPLOYMENT.md` and `render.yaml`.

## Run the tests
```bash
cd backend
pytest -v                          # fast, in-memory SQLite
pytest --cov=app                   # with coverage (about 94%)

cd ../frontend && npm test         # frontend unit tests (Node's built-in runner)
ruff check .                       # lint

# same tests on a real PostgreSQL server:
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/testdb pytest
```

## Project structure
```
backend/app/        FastAPI app (routers, models, schemas, services)
backend/tests/      pytest test cases
backend/Dockerfile  API image
frontend/src/       React app (pages, components, API client)
frontend/Dockerfile Website image (build + nginx)
n8n/                Importable reminder workflow
docs/               DB design, n8n guide, deployment guide, AI Usage Log
docker-compose.yml  Whole stack locally (db + api + web)
render.yaml         Render deployment blueprint
.github/workflows/  CI: lint, tests (SQLite + PostgreSQL), build, Docker
```

## Architecture
```
 Browser ──▶ React app (static files)
                │  HTTPS, JWT in Authorization header
                ▼
            FastAPI API ──▶ PostgreSQL (users, tests, resumes, notes chunks, chat, reminders)
              │    │
              │    └──▶ AI provider (resume review, coach answers, embeddings) with local fallbacks
              ▲
   n8n (schedule) ── X-API-Key ──▶ /api/internal/reminders/* ──▶ email
```

## Progress
- [x] Day 1: setup, DB design, auth (register/login/me), 12 tests, CI
- [x] Day 2: mock test tracker API (CRUD + summary), React frontend (login, register, dashboard, chart), 28 tests
- [x] Day 3: resume analyzer (PDF upload, AI review via Gemini/Claude, rule-based fallback), 49 tests
- [x] Day 4: RAG interview coach (upload notes, chunking, vector/keyword search, cited answers), 91 tests
- [x] Day 5: n8n reminder automation (preview + secured endpoints + importable workflow), login lock-out, error handling, 135 tests
- [x] Day 6: Docker + compose, CI (lint, SQLite + PostgreSQL tests, image build), Render blueprint, production safety checks, 162 backend tests (94% coverage) + 9 frontend tests
- [ ] Day 7: documentation, demo prep


## Screenshots

![PlaceMate AI Screenshot 1](<Screenshot (425).png>)

![PlaceMate AI Screenshot 2](<Screenshot (426).png>)

![PlaceMate AI Screenshot 3](<Screenshot (427).png>)

![PlaceMate AI Screenshot 4](<Screenshot (428).png>)

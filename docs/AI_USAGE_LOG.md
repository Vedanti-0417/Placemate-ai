# AI Usage Log

Fill one row for EVERY AI interaction. Be honest and specific - this is checked in the viva.

| # | Date | Tool | Task | Prompt (summary) | Output received | My changes / validation | Where used | Why accepted / changed / rejected |
|---|------|------|------|------------------|-----------------|-------------------------|------------|-----------------------------------|
| 1 | 2026-12-03 | Claude | Project scaffold + auth module (Day 1) | Asked for FastAPI project structure, JWT auth, DB design and tests for a placement-prep app | Folder structure, auth code, 12 tests, CI file, DB design | Ran all tests locally; read every file; <EDIT THIS: what YOU changed/verified> | backend/app/*, backend/tests/*, docs/DB_DESIGN.md | Accepted: standard pattern; bcrypt chosen over plain hashing for security |
| 2 | 2026-12-04 | Claude | Mock test tracker API + React frontend (Day 2) | Asked for CRUD API with ownership checks, summary endpoint, React login/register/dashboard with chart | MockTest model, router, 16 tests, React app (Vite + Recharts) | Ran all 28 tests; <EDIT THIS: what YOU changed/verified, e.g. tested UI in browser, tried editing/deleting> | backend/app/routers/mock_tests.py, frontend/src/* | Accepted: ownership scoping and validation are standard secure patterns |

# Deployment Guide

Two ways to run PlaceMate AI beyond `uvicorn` + `npm run dev`:

| | Where | Use it for |
|---|---|---|
| **A. Docker Compose** | your computer | proving the whole stack works in containers; a safe demo fallback |
| **B. Render Blueprint** | the internet | a public link for the evaluation |

## What was verified, and what was not

| Piece | Status |
|---|---|
| All tests on PostgreSQL 16 (not only SQLite) | Verified (147 passed, 94% coverage) |
| Backend with **runtime-only** packages, `ENVIRONMENT=production`, Render-style `postgres://` URL | Verified (register, login, CORS, rows saved in Postgres) |
| Frontend build in all 3 modes (same-site, remote API, dev) | Verified |
| nginx config: SPA routing, API proxy, 5 MB upload limit, headers | Verified with a real nginx |
| `docker compose` and the two Dockerfiles | **Not run** (no Docker where this was built). CI builds them for you, see below |
| `render.yaml` on Render | **Not run.** YAML is valid and follows Render's documented fields; Render validates it when you apply it |

The GitHub Actions `docker` job builds both images and starts the backend container, so the first push shows you whether the Dockerfiles work.

---

## A. Docker Compose on your computer (Windows)

1. Install **Docker Desktop** (docker.com), start it, and wait until it says "running".
2. In PowerShell, in the project root (the folder with `docker-compose.yml`):
```powershell
copy .env.example .env
python -c "import secrets; print(secrets.token_hex(16))"    # run twice: one value per secret
notepad .env
```
3. In `.env` set `POSTGRES_PASSWORD=` (first value) and `SECRET_KEY=` (a 64-character value: run `python -c "import secrets; print(secrets.token_hex(32))"`). Letters and digits only for the password.
4. Start everything:
```powershell
docker compose up --build
```
5. Open **http://localhost:8080**. API docs: http://localhost:8000/docs
6. Stop with `Ctrl + C`, then `docker compose down`. Your data stays in the `pgdata` volume. `docker compose down -v` deletes it.

How it works: the website container (nginx) serves the React files and forwards `/api/...` to the backend, so the browser talks to ONE address and no CORS setup is needed. The backend waits for the database to be healthy before starting.

---

## B. Render (free), step by step

### Know the free-tier limits first (from Render's documentation)
- A free web service **sleeps after 15 minutes without traffic**; waking takes about a minute. Open the site a few minutes before a demo.
- Its disk is **temporary**: SQLite files vanish on restart. That is why the blueprint uses PostgreSQL.
- A free Postgres database **expires 30 days after creation** and has no backups. Create it close to your evaluation date, and export anything you need.
- Free services **cannot send email through SMTP ports** (25, 465, 587). Only matters if you host n8n there.
- Check Render's current pricing page before relying on any of this; terms change.

### Steps
1. Push the project to GitHub (CI should be green first).
2. Create an account at render.com and connect GitHub.
3. **New -> Blueprint**, pick your repository. Render reads `render.yaml` and shows: a database (`placemate-db`), an API (`placemate-api`), a website (`placemate-web`).
4. Render asks for the values marked `sync: false`. Use the addresses the services will get:
   - `CORS_ORIGINS` = `https://placemate-web.onrender.com`
   - `FRONTEND_URL` = `https://placemate-web.onrender.com`
   - `VITE_API_URL` = `https://placemate-api.onrender.com`

   If a name is already taken, Render adds letters to the address. After the first deploy, read the real addresses on each service page and correct these three values (Environment tab), then redeploy. No slash at the end.
5. Click **Apply** and wait for the three services to finish deploying (the first build takes a few minutes).
6. If Render rejects the blueprint, read its message: it names the field. Fixing one field is usually enough; alternatively create the database, web service (Docker, root `backend`) and static site by hand with the same settings.

### Smoke test after deploying
In PowerShell (replace the address):
```powershell
curl.exe https://placemate-api.onrender.com/api/health
```
Expect `{"status":"ok","service":"placemate-ai"}` (the first call may take a minute). Then open the website and: register, add a mock test, upload a resume, upload notes and ask the coach a question.

### Turn on AI features (optional)
On the API service -> **Environment**: set `LLM_PROVIDER=gemini` and add `GEMINI_API_KEY`. Save (it redeploys). Never put keys in the repository.

### Connect n8n to the deployed API
See "Using the deployed backend" in `docs/N8N_SETUP.md`. The `N8N_API_KEY` is generated for you: copy it from the API service's Environment tab.

---

## Production safety built into the app
- `ENVIRONMENT=production` makes the app **refuse to start** if `SECRET_KEY` is the default or shorter than 32 characters (tested).
- CORS only allows the website addresses you list (tested).
- Database URLs from hosts (`postgres://...`) are converted automatically (tested).
- The backend container runs as a non-root user and has a health check.
- Dead database connections are replaced automatically (`pool_pre_ping`).
- Secrets live in environment variables only; `.env` is git-ignored.

## Known limits (say these honestly)
- Tables are created at startup (`create_all`). Changing an existing table later would need a migration tool such as Alembic.
- Rate limits and the login lock are kept in server memory: they reset on restart and are per instance.
- One backend instance only. Several instances would need shared storage (e.g. Redis) for those limits.
- Vector search compares embeddings in Python; fine for thousands of chunks, not millions.

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| API logs: `SECRET_KEY must be a random string...` | Production safety check. Set a 32+ character `SECRET_KEY` |
| Website loads but every request fails (browser console: CORS) | `CORS_ORIGINS` does not exactly match the website address (https, no trailing slash) |
| Website calls `127.0.0.1:8000` | `VITE_API_URL` was empty or missing at BUILD time. Set it, then redeploy the website |
| Refreshing `/resume` gives 404 | The rewrite rule `/*` -> `/index.html` is missing on the static site |
| First request takes about a minute | Free service was asleep. Normal |
| Data disappeared | Database expired (30 days) or you used SQLite on a free web service |
| `docker compose` says `POSTGRES_PASSWORD` not set | `.env` is missing or in the wrong folder (it belongs next to `docker-compose.yml`) |
| Compose backend: password authentication failed | You changed `POSTGRES_PASSWORD` after the volume was created. Run `docker compose down -v` once (this deletes data) |

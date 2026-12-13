# Deployment Guide

Two ways to run PlaceMate AI beyond `uvicorn` + `npm run dev`:

| | Where | Use it for |
|---|---|---|
| **A. Docker Compose** | your computer | proving the whole stack works in containers; a safe demo fallback |
| **B. Render Blueprint** | the internet | a public link for the evaluation |

## What was verified, and what was not

| Piece | Status |
|---|---|
| All tests on PostgreSQL 16 (not only SQLite) | Verified (241 passed, 94% coverage) |
| Backend with **runtime-only** packages, `ENVIRONMENT=production`, Render-style `postgres://` URL | Verified (register, login, CORS, rows saved in Postgres) |
| Frontend build in all 3 modes (same-site, remote API, dev) | Verified |
| nginx config: SPA routing, API proxy, 5 MB upload limit, headers | Verified with a real nginx |
| Streaming chat: real HTTP stream from a fake Gemini server through the real backend, on SQLite and on PostgreSQL; pieces arrive one by one through nginx | Verified |
| Real calls to Wikipedia, Stack Overflow and Google Search grounding | **Not verified** (the build environment cannot reach those sites). Request formats follow their public API documentation, and every failure falls back safely |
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

## "The backend is not running" on the live site: what it really means

The website shows this message whenever the browser gets **no usable response** at all. Four different things cause it:

| Cause | How to tell | Fix |
|---|---|---|
| **Free API was asleep** (most common for a friend opening the link cold) | `https://YOUR-API.onrender.com/api/health` loads after about a minute | The site now waits and shows a yellow "Waking up the server" banner. Open the link a few minutes before a demo |
| **Wrong `CORS_ORIGINS`** | Browser console (F12 -> Console) says "blocked by CORS policy" | Set it to your website address EXACTLY, e.g. `https://placemate-web-202o.onrender.com` (https, no trailing slash, the random letters included), then redeploy the API |
| **Wrong `VITE_API_URL`** | F12 -> Network tab: requests go to the wrong address | Set it to your API address, then **redeploy the website** (it is baked in at build time) |
| **A server crash (HTTP 500)** | The error message ends with `(ref a1b2c3d4)` | Render -> your API service -> **Logs**, search for that ref. The real error is printed next to it |

Older versions of this app hid every crash behind the "cannot reach the server" message (500 responses carried no CORS headers, so the browser reported a network failure). That is fixed and covered by a test; crashes now show a clean message with a reference code.

**Optional: keep the API awake.** A free uptime monitor that opens `https://YOUR-API.onrender.com/api/health` every 5 minutes stops the sleep. Render gives each account a monthly allowance of free instance hours, and one always-on service fits inside it; check Render's pricing page for the current numbers.

**AI answers need a key.** With `LLM_PROVIDER=none` (the blueprint default) the Coach can only return matching passages from your notes, and the resume review uses the built-in checklist. For ChatGPT-style written answers set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` on the API service.

**How the Coach answers (with an AI key on).**
- It replies in the language the student writes in (Hindi, Marathi, Arabic, Chinese, Spanish, Hinglish...), formatted as Markdown: headings, lists, tables, code blocks with a Copy button.
- Notes totalling up to `CONTEXT_STUFFING_CHARS` (default 15000 characters) are given to the AI **in full**, so nothing can be missed and a Hindi question about English notes still works. Bigger note sets go through search first.
- If the notes do not cover the question it still answers from general knowledge, and the answer is labelled "AI general knowledge (not from your notes)". Answers that use the notes show "From your notes + AI" and list only the notes actually cited.
- For **big** note sets in a different language from the question, keyword search cannot bridge the languages. Turn on meaning-based search: `EMBEDDING_PROVIDER=gemini`, then re-upload the notes.
- To trade speed for deeper reasoning, raise `GEMINI_THINKING_LEVEL` (default `low`).

**Answers from the web (when the notes do not cover a question).**
- With an AI key on, the coach first checks your notes. If they do not cover the question, it fetches **Wikipedia** (in the language of the question when that language has its own Wikipedia, e.g. Hindi, Marathi, Arabic, Chinese) and, for programming questions, **Stack Overflow**. The AI answers from those excerpts, names the site in its sentence, and the page lists the web pages used under the answer.
- It does **not** search for greetings or follow-ups like "explain more". The student can switch web search off with the checkbox under the chat box.
- `WEB_SEARCH_PROVIDER`: `open` (default, free), `google`, or `off`. Wikimedia asks every program to identify itself, so set `WEB_USER_AGENT` to your project name and email.
- **Google Search grounding is not available on the free Gemini tier** (Google's pricing page lists it as paid-tier only: a monthly allowance of free searches, then a per-search charge). If you set `WEB_SEARCH_PROVIDER=google` with a free key, the request is refused and the app falls back to the free sources automatically. When Google Search *is* used, Google requires its "Search Suggestions" box to be shown; the website does that.
- With **no AI key**, the coach can still show matching Wikipedia/Stack Overflow excerpts with links, but it cannot write an answer.

**Streaming.** The answer now appears word by word (`POST /api/chat/stream`), so the first words show up in about a second instead of after the whole answer is finished. The total time to finish is the same. If streaming cannot start (for example, a proxy blocks it), the website automatically asks for the whole answer instead. For more speed, set `GEMINI_MODEL` to a "Flash-Lite" model (check Google's current model list for the exact name), and keep `GEMINI_THINKING_LEVEL=low`.

**Old database, new code.** If you deployed an earlier version, the live database may lack newer columns. The app now adds missing columns at startup (see `app/schema_sync.py`) and logs `Schema sync: added missing column ...`.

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

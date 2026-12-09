# n8n Reminder Automation: Setup Guide (Windows)

## How it fits together

```
 n8n (runs on your PC)                          PlaceMate backend
 ┌──────────────────────┐   1. GET  /api/internal/reminders/due        ┌─────────────────┐
 │ Schedule: 8 AM daily │ ───────────────────────────────────────────▶ │ who is due +    │
 │ Send email (SMTP)    │ ◀─────── JSON list: email, subject, body ─── │ message text    │
 │                      │   2. send one email per student              │                 │
 │                      │   3. POST /api/internal/reminders/{id}/sent  │ saves last_sent │
 └──────────────────────┘ ───────────────────────────────────────────▶ └─────────────────┘
```

Design choices worth explaining:
- **Backend decides, n8n delivers.** All rules (who is due, what to say) live in tested Python code. n8n only schedules and sends.
- **Shared secret.** n8n proves who it is with an `X-API-Key` header. A logged-in student's token does NOT work on these endpoints (there is a test for this).
- **At-least-once delivery.** `/sent` is called only AFTER the email succeeds. If sending fails, the reminder is simply still due at the next run.

## Step 1: Create the secret key

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
Copy the printed text. Open `backend\.env` in Notepad and add (use YOUR key):
```
N8N_API_KEY=paste-the-key-here
FRONTEND_URL=http://localhost:5173
```
Restart the backend (`Ctrl + C`, then `uvicorn app.main:app --reload`).

## Step 2: Test the backend side without n8n

1. In the web app (Dashboard), turn **Email reminders** ON and click **Save**.
2. In a second PowerShell window (use `curl.exe`, not `curl`):
```powershell
curl.exe -H "X-API-Key: paste-the-key-here" http://127.0.0.1:8000/api/internal/reminders/due
```
You should see JSON with your email, a subject and a body. Without the header you get `401`.

## Step 3: Start n8n

```powershell
npx n8n
```
The first run downloads n8n and takes a few minutes. If it complains about your Node.js version, install the Node version it asks for. When it says it is ready, open **http://localhost:5678** and create the owner account.

## Step 4: Import the workflow

1. In n8n: **Workflows -> Create workflow**, then the **...** menu (top right) -> **Import from file**.
2. Choose `n8n\placemate-reminders.json` from this project.
3. Open **Get due reminders** and **Mark as sent**. In each, replace `PASTE_YOUR_N8N_API_KEY_HERE` with your key.
4. Open **Send email**:
   - Replace `YOUR_GMAIL_ADDRESS@gmail.com` in *From Email*.
   - **Credential -> Create new -> SMTP**: Host `smtp.gmail.com`, Port `465`, SSL/TLS ON, User = your Gmail address, Password = a Gmail **App Password**.
   - To get an App Password: Google Account -> Security -> turn on 2-Step Verification -> search "App passwords" -> create one. A normal Gmail password will NOT work.

> **Untested import:** this workflow file was checked for valid structure but not imported into a live n8n. n8n versions differ slightly. If a node shows a warning after import, open it and re-select the options shown in the diagram below, or build the 5 nodes by hand:
> Schedule Trigger -> HTTP Request (GET) -> IF (`{{ $json.email }}` is not empty) -> Send Email -> HTTP Request (POST).

## Step 5: Run and verify

1. Click **Execute workflow**. Check the inbox of the email you registered with.
2. Click **Execute workflow** again. Nobody is due now, so no second email is sent (that proves `/sent` worked).
3. Toggle the workflow **Active** (top right) so it runs every day at 8 AM.

## Using the deployed backend instead of localhost

In the two HTTP Request nodes, change `http://localhost:8000` to your API address (for example `https://placemate-api.onrender.com`) and use the `N8N_API_KEY` value from the Render dashboard (Environment tab). A free Render service sleeps after 15 idle minutes and needs about a minute to wake, so the first call of the day can be slow: set the HTTP Request node timeout to 120 seconds.

If you ever host n8n itself on a free Render service, note that free services block outbound SMTP ports (25, 465, 587), so email sending would fail there. Keep n8n on your own computer or use a host that allows SMTP.

## Limits to mention honestly

- n8n runs on your PC, so the 8 AM schedule only fires while the PC and n8n are running. For real use, host n8n (n8n Cloud or a small server).
- The email goes to the address used to register. There is no email verification yet.
- The login lock-out and the reminder due-check use server memory/time and are simple by design.

## Troubleshooting

| Problem | Fix |
|---|---|
| `503 Automation is not configured` | `N8N_API_KEY` is missing in `.env`, or the backend was not restarted |
| `401 Invalid API key` | The key in n8n differs from `.env` (check for extra spaces) |
| `ECONNREFUSED` in n8n | Backend is not running on port 8000 |
| Gmail "Invalid login" | Use an App Password, not your normal password |
| Empty list `[]` | No one has reminders ON, or they were already sent within 23 hours (daily) / 6 days 23 hours (weekly) |

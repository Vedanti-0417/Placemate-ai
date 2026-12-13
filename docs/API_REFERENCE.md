# API Reference

_Generated from the code on 2026-12-13 by `scripts/generate_docs.py`. Do not edit by hand: re-run the script._

**27 endpoints.** Interactive version while the backend runs: `http://127.0.0.1:8000/docs`.

## Conventions
- All bodies are JSON, except uploads which are `multipart/form-data`.
- Logged-in routes need the header `Authorization: Bearer <token>` (get a token from `/api/auth/login`).
- Errors look like `{"detail": "message"}`.

| Status | Meaning in this API |
|---|---|
| 200 / 201 / 204 | Success / created / success with no body |
| 401 | Missing, invalid or expired token; wrong password; bad API key |
| 404 | Not found, **or belongs to another user** (we never reveal which) |
| 409 | Conflict: email already registered, document limit reached |
| 413 | Upload too large |
| 422 | Validation failed (bad field, wrong file type, unreadable PDF) |
| 429 | Too many requests: login lock-out or a daily limit |
| 500 | Unexpected server error (generic message, details only in the server log) |
| 503 | Automation not configured (`N8N_API_KEY` missing) |

## Summary

| Method | Path | Who can call it | What it does |
|---|---|---|---|
| POST | `/api/auth/login` | Public | Login |
| GET | `/api/auth/me` | Bearer JWT (logged-in student) | Me |
| POST | `/api/auth/register` | Public | Register |
| GET | `/api/internal/reminders/due` | X-API-Key header (n8n only) | Due Reminders |
| POST | `/api/internal/reminders/{reminder_id}/sent` | X-API-Key header (n8n only) | Mark Sent |
| POST | `/api/chat` | Bearer JWT (logged-in student) | Send Message |
| GET | `/api/chat/history` | Bearer JWT (logged-in student) | History |
| DELETE | `/api/chat/history` | Bearer JWT (logged-in student) | Clear History |
| POST | `/api/chat/stream` | Bearer JWT (logged-in student) | Stream Message |
| GET | `/api/documents` | Bearer JWT (logged-in student) | List Documents |
| POST | `/api/documents` | Bearer JWT (logged-in student) | Upload Document |
| DELETE | `/api/documents/{document_id}` | Bearer JWT (logged-in student) | Delete Document |
| GET | `/api/health` | Public | Health |
| GET | `/api/health/ready` | Public | Ready |
| GET | `/api/mock-tests` | Bearer JWT (logged-in student) | List Tests |
| POST | `/api/mock-tests` | Bearer JWT (logged-in student) | Create Test |
| GET | `/api/mock-tests/summary` | Bearer JWT (logged-in student) | Summary |
| GET | `/api/mock-tests/{test_id}` | Bearer JWT (logged-in student) | Get Test |
| PUT | `/api/mock-tests/{test_id}` | Bearer JWT (logged-in student) | Update Test |
| DELETE | `/api/mock-tests/{test_id}` | Bearer JWT (logged-in student) | Delete Test |
| GET | `/api/reminders` | Bearer JWT (logged-in student) | Get Reminder |
| PUT | `/api/reminders` | Bearer JWT (logged-in student) | Save Reminder |
| GET | `/api/reminders/preview` | Bearer JWT (logged-in student) | Preview |
| GET | `/api/resumes` | Bearer JWT (logged-in student) | List Resumes |
| POST | `/api/resumes/analyze` | Bearer JWT (logged-in student) | Analyze Resume |
| GET | `/api/resumes/{resume_id}` | Bearer JWT (logged-in student) | Get Resume |
| DELETE | `/api/resumes/{resume_id}` | Bearer JWT (logged-in student) | Delete Resume |

## auth

### POST `/api/auth/login`

**Access:** Public

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `email` | string (email) | yes |  |
| `password` | string | yes |  |

**Success response:** `200` Token

### GET `/api/auth/me`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` UserOut

### POST `/api/auth/register`

**Access:** Public

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `full_name` | string | yes | min length 2; max length 100 |
| `email` | string (email) | yes |  |
| `password` | string | yes | min length 8; max length 72 |

**Success response:** `201` UserOut


## automation

### GET `/api/internal/reminders/due`

**Access:** X-API-Key header (n8n only)

A bare JSON array: n8n turns each element into its own item, one email per student.

**Success response:** `200` list of DueReminder

### POST `/api/internal/reminders/{reminder_id}/sent`

**Access:** X-API-Key header (n8n only)

n8n calls this AFTER the email went out. If sending fails, this is skipped and the
reminder is simply picked up again at the next run (at-least-once delivery).

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `reminder_id` | path | integer | yes |

**Success response:** `204`


## chat

### POST `/api/chat`

**Access:** Bearer JWT (logged-in student)

Waits for the whole answer. The website uses /stream instead; this stays for simple clients.

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `message` | string | yes | min length 1; max length 2000 |
| `web` | boolean | no |  |

**Success response:** `200` ChatResponse

### GET `/api/chat/history`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` list of ChatMessageOut

### DELETE `/api/chat/history`

**Access:** Bearer JWT (logged-in student)

**Success response:** `204`

### POST `/api/chat/stream`

**Access:** Bearer JWT (logged-in student)

Same as POST /api/chat, but the answer is sent piece by piece (server-sent events):
`status` (what the coach is doing), `delta` (a piece of the answer), then one `final` with everything.

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `message` | string | yes | min length 1; max length 2000 |
| `web` | boolean | no |  |

**Success response:** `200`


## documents

### GET `/api/documents`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` list of DocumentOut

### POST `/api/documents`

**Access:** Bearer JWT (logged-in student)

**Request body (multipart/form-data)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `file` | string (binary) | yes |  |
| `title` | string (optional) | no |  |

**Success response:** `201` DocumentUploadOut

### DELETE `/api/documents/{document_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `document_id` | path | integer | yes |

**Success response:** `204`


## health

### GET `/api/health`

**Access:** Public

Cheap check used by hosting platforms and the website's 'wake up' ping. Does not touch the database.

**Success response:** `200`

### GET `/api/health/ready`

**Access:** Public

Deeper check: can the app actually reach its database?

**Success response:** `200`


## mock-tests

### GET `/api/mock-tests`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` list of MockTestOut

### POST `/api/mock-tests`

**Access:** Bearer JWT (logged-in student)

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `company` | string | yes | min length 1; max length 100 |
| `test_type` | string | no | one of: company, ai_mock |
| `score` | number | yes | min 0.0 |
| `max_score` | number | yes | greater than 0.0 |
| `taken_on` | string (date) | yes |  |
| `notes` | string (optional) | no |  |

**Success response:** `201` MockTestOut

### GET `/api/mock-tests/summary`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` MockTestSummary

### GET `/api/mock-tests/{test_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `test_id` | path | integer | yes |

**Success response:** `200` MockTestOut

### PUT `/api/mock-tests/{test_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `test_id` | path | integer | yes |

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `company` | string | yes | min length 1; max length 100 |
| `test_type` | string | no | one of: company, ai_mock |
| `score` | number | yes | min 0.0 |
| `max_score` | number | yes | greater than 0.0 |
| `taken_on` | string (date) | yes |  |
| `notes` | string (optional) | no |  |

**Success response:** `200` MockTestOut

### DELETE `/api/mock-tests/{test_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `test_id` | path | integer | yes |

**Success response:** `204`


## reminders

### GET `/api/reminders`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` ReminderOut

### PUT `/api/reminders`

**Access:** Bearer JWT (logged-in student)

Create-or-update (one row per user), so calling it twice never makes duplicates.

**Request body (JSON)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `frequency` | string | no | one of: daily, weekly |
| `is_active` | boolean | no |  |

**Success response:** `200` ReminderOut

### GET `/api/reminders/preview`

**Access:** Bearer JWT (logged-in student)

Shows exactly what the next reminder email would say (works without n8n).

**Success response:** `200` ReminderPreview


## resumes

### GET `/api/resumes`

**Access:** Bearer JWT (logged-in student)

**Success response:** `200` list of ResumeListItem

### POST `/api/resumes/analyze`

**Access:** Bearer JWT (logged-in student)

**Request body (multipart/form-data)**

| Field | Type | Required | Rules |
|---|---|---|---|
| `file` | string (binary) | yes |  |
| `target_role` | string (optional) | no |  |

**Success response:** `201` ResumeOut

### GET `/api/resumes/{resume_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `resume_id` | path | integer | yes |

**Success response:** `200` ResumeOut

### DELETE `/api/resumes/{resume_id}`

**Access:** Bearer JWT (logged-in student)

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `resume_id` | path | integer | yes |

**Success response:** `204`


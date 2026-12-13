# Database Schema

_Generated from the SQLAlchemy models on 2026-12-13 by `scripts/generate_docs.py`._

**7 tables.** SQLite for development, PostgreSQL in production (the whole test suite passes on both).

## Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ chat_messages : "user_id"
    users ||--o{ documents : "user_id"
    users ||--o{ mock_tests : "user_id"
    users ||--o| reminders : "user_id"
    users ||--o{ resumes : "user_id"
    documents ||--o{ document_chunks : "document_id"
    users ||--o{ document_chunks : "user_id"
```

## `users`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `full_name` | VARCHAR(100) |  | no |  |
| `email` | VARCHAR(255) |  | no | unique |
| `hashed_password` | VARCHAR(255) |  | no |  |
| `role` | VARCHAR(20) |  | no | default 'student' |
| `created_at` | DATETIME |  | no |  |

## `chat_messages`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `user_id` | INTEGER | FK -> users.id | no | indexed |
| `role` | VARCHAR(10) |  | no |  |
| `content` | TEXT |  | no |  |
| `sources` | TEXT |  | yes |  |
| `mode` | VARCHAR(20) |  | yes |  |
| `web_sources` | TEXT |  | yes |  |
| `search_suggestions` | TEXT |  | yes |  |
| `created_at` | DATETIME |  | no | indexed |

## `documents`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `user_id` | INTEGER | FK -> users.id | no | indexed |
| `title` | VARCHAR(255) |  | no |  |
| `filename` | VARCHAR(255) |  | no |  |
| `chunk_count` | INTEGER |  | no | default 0 |
| `created_at` | DATETIME |  | no |  |

## `mock_tests`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `user_id` | INTEGER | FK -> users.id | no | indexed |
| `company` | VARCHAR(100) |  | no |  |
| `test_type` | VARCHAR(30) |  | no | default 'company' |
| `score` | FLOAT |  | no |  |
| `max_score` | FLOAT |  | no |  |
| `taken_on` | DATE |  | no |  |
| `notes` | TEXT |  | yes |  |

## `reminders`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `user_id` | INTEGER | FK -> users.id | no | unique |
| `frequency` | VARCHAR(10) |  | no | default 'daily' |
| `is_active` | BOOLEAN |  | no | default False |
| `last_sent_at` | DATETIME |  | yes |  |

## `resumes`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `user_id` | INTEGER | FK -> users.id | no | indexed |
| `filename` | VARCHAR(255) |  | no |  |
| `target_role` | VARCHAR(100) |  | yes |  |
| `ai_score` | INTEGER |  | no |  |
| `ai_feedback` | TEXT |  | no |  |
| `analysis_source` | VARCHAR(20) |  | no |  |
| `created_at` | DATETIME |  | no | indexed |

## `document_chunks`

| Column | Type | Key | Nullable | Notes |
|---|---|---|---|---|
| `id` | INTEGER | PK | no |  |
| `document_id` | INTEGER | FK -> documents.id | no | indexed |
| `user_id` | INTEGER | FK -> users.id | no | indexed |
| `chunk_index` | INTEGER |  | no |  |
| `text` | TEXT |  | no |  |
| `embedding` | TEXT |  | yes |  |


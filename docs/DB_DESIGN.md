# Database Design - PlaceMate AI

Database: SQLite (dev) / PostgreSQL (prod). ORM: SQLAlchemy.

## ER overview

```
users 1 ──< mock_tests
users 1 ──< resumes
users 1 ──< documents 1 ──< document_chunks (text + embedding)
users 1 ──< chat_messages
users 1 ──< reminders
```

## Tables

### users  (implemented - Day 1)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| full_name | VARCHAR(100) | |
| email | VARCHAR(255) | UNIQUE, stored lowercase |
| hashed_password | VARCHAR(255) | bcrypt hash |
| role | VARCHAR(20) | student / admin |
| created_at | TIMESTAMP | UTC |

### mock_tests  (implemented - Day 2)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK -> users.id | |
| company | VARCHAR(100) | e.g. TCS, Infosys, or "AI mock" |
| test_type | VARCHAR(30) | company / ai_mock |
| score | FLOAT | |
| max_score | FLOAT | |
| taken_on | DATE | |
| notes | TEXT | |

### resumes  (implemented - Day 3)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK -> users.id | |
| filename | VARCHAR(255) | |
| target_role | VARCHAR(100) | optional |
| ai_score | INTEGER | 0-100, clamped |
| ai_feedback | TEXT | JSON: summary, strengths, improvements, keywords |
| analysis_source | VARCHAR(20) | ai / rule_based |
| created_at | TIMESTAMP | |

Design note: resume text is NOT stored (privacy); only the feedback is kept.

### documents  (implemented - Day 4, RAG knowledge base)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK -> users.id | |
| title | VARCHAR(255) | |
| filename | VARCHAR(255) | |
| chunk_count | INTEGER | |
| created_at | TIMESTAMP | |

### document_chunks  (implemented - Day 4, our "vector store")
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| document_id | FK -> documents.id | cascade delete |
| user_id | FK -> users.id | search is always filtered by this (privacy boundary) |
| chunk_index | INTEGER | order inside the document |
| text | TEXT | ~800 characters, 150 overlap |
| embedding | TEXT (JSON) | list of floats, NULL when embeddings are off/failed |

Design note: vectors live in SQLite and are compared with cosine similarity in Python. With a
few hundred chunks per student this is fast and needs no extra service. For thousands of users the
production swap is pgvector or Chroma behind the same `retrieve()` function.

### chat_messages  (implemented - Day 4)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK -> users.id | |
| role | VARCHAR(10) | user / assistant |
| content | TEXT | |
| sources | TEXT (JSON) | citations shown under the answer |
| mode | VARCHAR(20) | ai / extractive / no_context |
| created_at | TIMESTAMP | |

### reminders  (implemented - Day 5, n8n)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| user_id | FK -> users.id | UNIQUE: one setting row per user |
| frequency | VARCHAR(10) | daily / weekly |
| is_active | BOOLEAN | |
| last_sent_at | TIMESTAMP | set by n8n after the email is sent |

## Planned API endpoints (target 5+, currently 25 done)
| Method | Path | Status |
|---|---|---|
| GET | /api/health | Day 1 done |
| POST | /api/auth/register | Day 1 done |
| POST | /api/auth/login | Day 1 done |
| GET | /api/auth/me | Day 1 done |
| POST | /api/mock-tests | Day 2 done |
| GET | /api/mock-tests | Day 2 done |
| GET | /api/mock-tests/summary | Day 2 done |
| GET/PUT/DELETE | /api/mock-tests/{id} | Day 2 done |
| POST | /api/resumes/analyze | Day 3 done |
| GET | /api/resumes, /api/resumes/{id} | Day 3 done |
| DELETE | /api/resumes/{id} | Day 3 done |
| POST/GET | /api/documents | Day 4 done |
| DELETE | /api/documents/{id} | Day 4 done |
| POST | /api/chat | Day 4 done |
| GET/DELETE | /api/chat/history | Day 4 done |
| GET, PUT | /api/reminders | Day 5 done |
| GET | /api/reminders/preview | Day 5 done |
| GET | /api/internal/reminders/due (n8n, API key) | Day 5 done |
| POST | /api/internal/reminders/{id}/sent (n8n, API key) | Day 5 done |

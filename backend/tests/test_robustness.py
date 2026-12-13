"""Failures seen on a real deployment: odd PDFs, old database tables, database outages."""
import pytest
from sqlalchemy import create_engine, inspect, text

from app.schema_sync import sync_missing_columns
from app.services import pdf_text
from tests.pdf_helpers import GOOD_RESUME, make_pdf


# ---------------- readiness ----------------
def test_ready_endpoint_checks_the_database(client):
    res = client.get("/api/health/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_health_endpoint_is_cheap_and_always_up(client):
    assert client.get("/api/health").json()["status"] == "ok"


# ---------------- odd PDFs must give a friendly 422, never a 500 ----------------
class ExplodingReader:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("pypdf blew up on a strange file")


def test_unexpected_pdf_parser_crash_becomes_friendly_error(monkeypatch):
    monkeypatch.setattr(pdf_text, "PdfReader", ExplodingReader)
    with pytest.raises(pdf_text.PdfError, match="Could not read this PDF"):
        pdf_text.extract_text(make_pdf(GOOD_RESUME))


def test_resume_upload_with_crashing_parser_returns_422(client, auth_headers, monkeypatch):
    monkeypatch.setattr(pdf_text, "PdfReader", ExplodingReader)
    files = {"file": ("resume.pdf", make_pdf(GOOD_RESUME), "application/pdf")}
    res = client.post("/api/resumes/analyze", files=files, headers=auth_headers)
    assert res.status_code == 422
    assert "Could not read" in res.json()["detail"]


def test_notes_upload_with_crashing_parser_returns_422(client, auth_headers, monkeypatch):
    monkeypatch.setattr(pdf_text, "PdfReader", ExplodingReader)
    files = {"file": ("notes.pdf", make_pdf(GOOD_RESUME), "application/pdf")}
    res = client.post("/api/documents", files=files, headers=auth_headers)
    assert res.status_code == 422


# ---------------- schema sync: tables created by an OLDER version of the app ----------------
@pytest.fixture()
def old_db():
    engine = create_engine("sqlite://")
    yield engine
    engine.dispose()


def _columns(engine, table):
    return {c["name"] for c in inspect(engine).get_columns(table)}


def test_missing_nullable_columns_are_added(old_db):
    with old_db.begin() as c:
        c.execute(text("CREATE TABLE chat_messages (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, "
                       "role VARCHAR(10) NOT NULL, content TEXT NOT NULL, created_at DATETIME)"))
    added = sync_missing_columns(old_db)
    assert set(added) == {
        "chat_messages.sources", "chat_messages.mode",
        "chat_messages.web_sources", "chat_messages.search_suggestions",
    }
    assert {"sources", "mode", "web_sources", "search_suggestions"} <= _columns(old_db, "chat_messages")


def test_schema_sync_is_idempotent(old_db):
    with old_db.begin() as c:
        c.execute(text("CREATE TABLE document_chunks (id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL, "
                       "user_id INTEGER NOT NULL, chunk_index INTEGER NOT NULL, text TEXT NOT NULL)"))
    assert sync_missing_columns(old_db) == ["document_chunks.embedding"]
    assert sync_missing_columns(old_db) == []  # second run changes nothing


def test_not_null_column_with_default_is_added_and_old_rows_get_the_default(old_db):
    with old_db.begin() as c:
        c.execute(text("CREATE TABLE reminders (id INTEGER PRIMARY KEY, user_id INTEGER, frequency VARCHAR(10), "
                       "last_sent_at DATETIME)"))
        c.execute(text("INSERT INTO reminders (id, user_id, frequency) VALUES (1, 7, 'daily')"))
    assert sync_missing_columns(old_db) == ["reminders.is_active"]
    with old_db.connect() as c:
        assert c.execute(text("SELECT is_active FROM reminders WHERE id = 1")).scalar() in (0, False)


def test_not_null_column_without_default_is_skipped_not_crashed(old_db):
    with old_db.begin() as c:  # 'full_name' is NOT NULL with no default: cannot be added safely
        c.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(255), hashed_password VARCHAR(255))"))
    added = sync_missing_columns(old_db)
    assert "users.full_name" not in added
    assert "users.role" in added  # the one that has a default IS added


def test_up_to_date_database_is_left_alone(client):
    from app.database import Base
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    assert sync_missing_columns(engine) == []


# ---------------- a "nothing found" reply should say what CAN be asked ----------------
def test_no_match_reply_suggests_topics_from_the_users_notes(client, auth_headers):
    notes = (
        "Normalization reduces redundancy in a relational database. Normalization has several normal forms. "
        "A transaction must satisfy atomicity, consistency, isolation and durability in the database."
    )
    client.post("/api/documents", headers=auth_headers, files={"file": ("dbms.txt", notes.encode(), "text/plain")})
    body = client.post("/api/chat", headers=auth_headers, json={"message": "kubernetes helm charts"}).json()
    assert body["mode"] == "no_context"
    assert "Topics that appear in your notes include" in body["answer"]
    assert "normalization" in body["answer"]


def test_top_terms_only_looks_at_the_users_own_notes(client, auth_headers):
    from tests.conftest import USER  # noqa: F401
    other = {"full_name": "Ravi Kumar", "email": "ravi@example.com", "password": "AnotherPass123"}
    client.post("/api/auth/register", json=other)
    token = client.post("/api/auth/login", json={"email": other["email"], "password": other["password"]}).json()["access_token"]
    client.post("/api/documents", headers={"Authorization": f"Bearer {token}"},
                files={"file": ("secret.txt", b"Confidential quarterly blueprint strategy details for the project plan.", "text/plain")})
    # Asha has no notes, so she must not be told about Ravi's topics
    body = client.post("/api/chat", headers=auth_headers, json={"message": "anything here"}).json()
    assert "blueprint" not in body["answer"]


def test_top_terms_are_clean_and_ordered_by_frequency(client, auth_headers):
    notes = "Deadlock deadlock deadlock. Scheduling scheduling. Paging happens here, and the kernel handles it."
    client.post("/api/documents", headers=auth_headers, files={"file": ("os.txt", " ".join([notes] * 3).encode(), "text/plain")})
    body = client.post("/api/chat", headers=auth_headers, json={"message": "kubernetes helm charts"}).json()
    topics = body["answer"].split("include: ")[1].rstrip(".").split(", ")
    assert topics[0] == "deadlock" and topics[1] == "scheduling"  # most frequent first
    assert all("." not in t for t in topics)  # no stray punctuation

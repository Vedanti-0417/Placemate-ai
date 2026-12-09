"""Test setup: each test gets a fresh in-memory database."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.services.throttle import login_throttle


@pytest.fixture(autouse=True)
def no_real_ai_calls(monkeypatch):
    """Safety net: tests must NEVER call a real AI API, even if your .env has a key."""
    monkeypatch.setattr(settings, "llm_provider", "none")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "embedding_provider", "none")


@pytest.fixture(autouse=True)
def reset_login_throttle():
    login_throttle.clear()
    yield
    login_throttle.clear()


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # share one in-memory DB across connections
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


USER = {"full_name": "Asha Patil", "email": "asha@example.com", "password": "StrongPass123"}


@pytest.fixture()
def registered_user(client):
    client.post("/api/auth/register", json=USER)
    return USER


@pytest.fixture()
def auth_headers(client, registered_user):
    res = client.post("/api/auth/login", json={"email": USER["email"], "password": USER["password"]})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}

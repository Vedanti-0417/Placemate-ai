"""Deployment-related settings. `_env_file=None` keeps your real .env out of these tests."""
import pytest
from pydantic import ValidationError

from app.config import DEFAULT_SECRET_KEY, Settings

STRONG = "x" * 40


def make(**kw):
    return Settings(_env_file=None, **kw)


# ---------------- database URL normalisation ----------------
@pytest.mark.parametrize(
    "given,expected",
    [
        ("postgres://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("sqlite:///./placemate.db", "sqlite:///./placemate.db"),
    ],
)
def test_database_url_gets_the_right_driver(given, expected):
    assert make(database_url=given).database_url == expected


# ---------------- production safety ----------------
def test_development_allows_default_secret():
    assert make(environment="development").secret_key == DEFAULT_SECRET_KEY


def test_production_refuses_default_secret():
    with pytest.raises(ValidationError):
        make(environment="production")


def test_production_refuses_short_secret():
    with pytest.raises(ValidationError):
        make(environment="production", secret_key="short")


def test_production_accepts_strong_secret():
    assert make(environment="production", secret_key=STRONG).secret_key == STRONG


def test_production_check_ignores_letter_case():
    with pytest.raises(ValidationError):
        make(environment="PRODUCTION")


# ---------------- CORS ----------------
def test_cors_origins_are_parsed_and_cleaned():
    s = make(cors_origins=" https://a.example.com/ , https://b.example.com ,, ")
    assert s.cors_origin_list == ["https://a.example.com", "https://b.example.com"]


def test_allowed_origin_gets_cors_header(client):
    res = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_unknown_origin_gets_no_cors_header(client):
    res = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in res.headers

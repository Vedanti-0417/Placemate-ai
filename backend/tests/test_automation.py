"""The endpoints n8n calls. Time is faked by patching reminder_service.utcnow."""
from datetime import datetime, timedelta, timezone

import pytest

from app.config import settings
from app.services import reminder_service

KEY = {"X-API-Key": "test-secret-key"}
DUE = "/api/internal/reminders/due"


@pytest.fixture(autouse=True)
def automation_enabled(monkeypatch):
    monkeypatch.setattr(settings, "n8n_api_key", "test-secret-key")


@pytest.fixture()
def clock(monkeypatch):
    """A controllable 'now'. Usage: clock.advance(hours=24)."""
    class Clock:
        now = datetime(2026, 12, 7, 8, 0, tzinfo=timezone.utc)

        def advance(self, **kw):
            self.now += timedelta(**kw)

    c = Clock()
    monkeypatch.setattr(reminder_service, "utcnow", lambda: c.now)
    return c


def _enable(client, headers, frequency="daily", active=True):
    client.put("/api/reminders", json={"frequency": frequency, "is_active": active}, headers=headers)


def _mark_sent(client, reminder_id):
    return client.post(f"/api/internal/reminders/{reminder_id}/sent", headers=KEY)


# ---------------- security ----------------
def test_disabled_when_no_key_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "n8n_api_key", "")
    assert client.get(DUE, headers=KEY).status_code == 503


def test_missing_key_rejected(client):
    assert client.get(DUE).status_code == 401


def test_wrong_key_rejected(client):
    assert client.get(DUE, headers={"X-API-Key": "nope"}).status_code == 401


def test_user_jwt_cannot_call_internal_endpoints(client, auth_headers):
    """A logged-in student must NOT be able to read everyone's emails."""
    assert client.get(DUE, headers=auth_headers).status_code == 401


def test_mark_sent_also_requires_key(client):
    assert client.post("/api/internal/reminders/1/sent").status_code == 401


# ---------------- who is due ----------------
def test_nobody_due_by_default(client, registered_user):
    assert client.get(DUE, headers=KEY).json() == []


def test_active_reminder_is_due_and_contains_email_content(client, auth_headers, clock):
    _enable(client, auth_headers)
    items = client.get(DUE, headers=KEY).json()
    assert len(items) == 1
    item = items[0]
    assert item["email"] == "asha@example.com"
    assert item["frequency"] == "daily"
    assert "Asha" in item["body"] and item["subject"]


def test_inactive_reminder_not_due(client, auth_headers, clock):
    _enable(client, auth_headers, active=False)
    assert client.get(DUE, headers=KEY).json() == []


def test_not_due_again_right_after_sending(client, auth_headers, clock):
    _enable(client, auth_headers)
    rid = client.get(DUE, headers=KEY).json()[0]["reminder_id"]
    assert _mark_sent(client, rid).status_code == 204
    assert client.get(DUE, headers=KEY).json() == []


def test_daily_due_again_next_day(client, auth_headers, clock):
    _enable(client, auth_headers, "daily")
    rid = client.get(DUE, headers=KEY).json()[0]["reminder_id"]
    _mark_sent(client, rid)
    clock.advance(hours=12)
    assert client.get(DUE, headers=KEY).json() == []
    clock.advance(hours=12)  # 24h in total
    assert len(client.get(DUE, headers=KEY).json()) == 1


def test_weekly_waits_a_full_week(client, auth_headers, clock):
    _enable(client, auth_headers, "weekly")
    rid = client.get(DUE, headers=KEY).json()[0]["reminder_id"]
    _mark_sent(client, rid)
    clock.advance(days=3)
    assert client.get(DUE, headers=KEY).json() == []
    clock.advance(days=4)  # 7 days in total
    assert len(client.get(DUE, headers=KEY).json()) == 1


def test_failed_email_is_retried_next_run(client, auth_headers, clock):
    """If n8n never calls /sent (email failed), the reminder stays due: nothing is lost."""
    _enable(client, auth_headers)
    assert len(client.get(DUE, headers=KEY).json()) == 1
    clock.advance(hours=1)
    assert len(client.get(DUE, headers=KEY).json()) == 1


def test_only_due_users_are_returned(client, auth_headers, clock):
    other = {"full_name": "Ravi Kumar", "email": "ravi@example.com", "password": "AnotherPass123"}
    client.post("/api/auth/register", json=other)
    token = client.post("/api/auth/login", json={"email": other["email"], "password": other["password"]}).json()["access_token"]
    ravi = {"Authorization": f"Bearer {token}"}

    _enable(client, auth_headers)
    _enable(client, ravi)
    items = client.get(DUE, headers=KEY).json()
    assert {i["email"] for i in items} == {"asha@example.com", "ravi@example.com"}

    ids = {i["email"]: i["reminder_id"] for i in items}
    _mark_sent(client, ids["asha@example.com"])
    assert [i["email"] for i in client.get(DUE, headers=KEY).json()] == ["ravi@example.com"]


def test_mark_sent_unknown_reminder_404(client):
    assert _mark_sent(client, 9999).status_code == 404


def test_mark_sent_updates_last_sent_at(client, auth_headers, clock):
    _enable(client, auth_headers)
    rid = client.get(DUE, headers=KEY).json()[0]["reminder_id"]
    _mark_sent(client, rid)
    assert client.get("/api/reminders", headers=auth_headers).json()["last_sent_at"] is not None

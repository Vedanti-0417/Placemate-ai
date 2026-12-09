import pytest

from app.services import reminder_service
from tests.conftest import USER


def _other_headers(client):
    other = {"full_name": "Ravi Kumar", "email": "ravi@example.com", "password": "AnotherPass123"}
    client.post("/api/auth/register", json=other)
    res = client.post("/api/auth/login", json={"email": other["email"], "password": other["password"]})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


# ---------------- settings ----------------
def test_reminders_require_login(client):
    assert client.get("/api/reminders").status_code == 401
    assert client.put("/api/reminders", json={"frequency": "daily", "is_active": True}).status_code == 401
    assert client.get("/api/reminders/preview").status_code == 401


def test_default_settings_are_off(client, auth_headers):
    body = client.get("/api/reminders", headers=auth_headers).json()
    assert body == {"frequency": "daily", "is_active": False, "last_sent_at": None}


def test_save_and_read_settings(client, auth_headers):
    res = client.put("/api/reminders", json={"frequency": "weekly", "is_active": True}, headers=auth_headers)
    assert res.status_code == 200
    body = client.get("/api/reminders", headers=auth_headers).json()
    assert body["frequency"] == "weekly" and body["is_active"] is True


def test_saving_twice_updates_instead_of_duplicating(client, auth_headers):
    client.put("/api/reminders", json={"frequency": "daily", "is_active": True}, headers=auth_headers)
    res = client.put("/api/reminders", json={"frequency": "weekly", "is_active": False}, headers=auth_headers)
    assert res.status_code == 200  # a duplicate row would violate the unique user_id and give 500
    assert client.get("/api/reminders", headers=auth_headers).json()["frequency"] == "weekly"


def test_invalid_frequency_rejected(client, auth_headers):
    res = client.put("/api/reminders", json={"frequency": "hourly", "is_active": True}, headers=auth_headers)
    assert res.status_code == 422


def test_settings_are_private_per_user(client, auth_headers):
    client.put("/api/reminders", json={"frequency": "weekly", "is_active": True}, headers=auth_headers)
    other = _other_headers(client)
    assert client.get("/api/reminders", headers=other).json()["is_active"] is False


# ---------------- preview ----------------
def test_preview_greets_user_by_first_name(client, auth_headers):
    body = client.get("/api/reminders/preview", headers=auth_headers).json()
    assert "Asha" in body["body"]
    assert "daily" in body["subject"]
    assert "first mock test" in body["body"]  # brand-new user gets the onboarding nudge


def test_preview_uses_saved_frequency_and_real_stats(client, auth_headers):
    client.put("/api/reminders", json={"frequency": "weekly", "is_active": True}, headers=auth_headers)
    from datetime import date

    client.post("/api/mock-tests", headers=auth_headers, json={
        "company": "TCS", "test_type": "company", "score": 30, "max_score": 40,
        "taken_on": date.today().isoformat(),
    })
    body = client.get("/api/reminders/preview", headers=auth_headers).json()
    assert "weekly" in body["subject"]
    assert "Mock tests logged: 1" in body["body"]
    assert "75.0%" in body["body"]


# ---------------- suggestion rules (pure function) ----------------
@pytest.mark.parametrize(
    "args,expected",
    [
        ((0, None, "not_enough_data", False, False), "first mock test"),
        ((5, 4, "steady", True, True), "4 days"),
        ((5, 0, "declining", True, True), "dipped"),
        ((5, 0, "steady", False, True), "resume"),
        ((5, 0, "steady", True, False), "notes"),
        ((5, 0, "improving", True, True), "Keep the streak"),
    ],
)
def test_suggestion_rules(args, expected):
    assert expected in reminder_service.suggest(*args)


def test_overdue_rule_beats_other_rules():
    # 10 days since last test AND no resume: the overdue nudge must win
    assert "10 days" in reminder_service.suggest(3, 10, "declining", False, False)

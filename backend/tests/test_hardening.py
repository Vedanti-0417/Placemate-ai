"""Login throttling and the global error handler."""
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from tests.conftest import USER


def _login(client, password):
    return client.post("/api/auth/login", json={"email": USER["email"], "password": password})


# ---------------- login throttle ----------------
def test_account_locks_after_too_many_failures(client, registered_user):
    for _ in range(settings.login_max_failures):
        assert _login(client, "WrongPass000").status_code == 401
    res = _login(client, "WrongPass000")
    assert res.status_code == 429
    assert "Retry-After" in res.headers


def test_correct_password_is_refused_while_locked(client, registered_user):
    for _ in range(settings.login_max_failures):
        _login(client, "WrongPass000")
    assert _login(client, USER["password"]).status_code == 429


def test_success_resets_the_failure_counter(client, registered_user):
    for _ in range(settings.login_max_failures - 1):
        _login(client, "WrongPass000")
    assert _login(client, USER["password"]).status_code == 200  # resets
    for _ in range(settings.login_max_failures - 1):
        assert _login(client, "WrongPass000").status_code == 401  # would be locked without the reset


def test_lock_is_per_email(client, registered_user):
    for _ in range(settings.login_max_failures):
        _login(client, "WrongPass000")
    other = client.post("/api/auth/login", json={"email": "someone.else@example.com", "password": "Whatever123"})
    assert other.status_code == 401  # a different email is not locked


def test_lock_expires_after_the_window(client, registered_user, monkeypatch):
    import time as time_module

    from app.services import throttle

    for _ in range(settings.login_max_failures):
        _login(client, "WrongPass000")
    assert _login(client, USER["password"]).status_code == 429
    real = time_module.monotonic()
    monkeypatch.setattr(throttle.time, "monotonic", lambda: real + settings.login_window_seconds + 5)
    assert _login(client, USER["password"]).status_code == 200


# ---------------- global error handler ----------------
@app.get("/api/_boom_for_test", include_in_schema=False)
def _boom():
    raise RuntimeError("secret database password is hunter2")


def test_unexpected_errors_return_generic_json_without_internals():
    with TestClient(app, raise_server_exceptions=False) as c:
        res = c.get("/api/_boom_for_test")
    assert res.status_code == 500
    body = res.json()
    assert body["detail"] == "Something went wrong on our side. Please try again."
    assert "hunter2" not in res.text


def test_server_errors_carry_a_request_id_for_log_lookup():
    with TestClient(app, raise_server_exceptions=False) as c:
        res = c.get("/api/_boom_for_test")
    assert res.json()["request_id"] == res.headers["X-Request-ID"]
    assert len(res.json()["request_id"]) == 8


def test_server_errors_still_carry_cors_headers():
    """Regression: without CORS headers the browser hides a 500 as 'cannot reach the server'."""
    with TestClient(app, raise_server_exceptions=False) as c:
        res = c.get("/api/_boom_for_test", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 500
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "x-request-id" in res.headers.get("access-control-expose-headers", "").lower()


def test_responses_carry_a_timing_header(client):
    res = client.get("/api/health")
    assert res.headers["X-Process-Time"].endswith("ms")

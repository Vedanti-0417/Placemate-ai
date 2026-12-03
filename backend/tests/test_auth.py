from tests.conftest import USER


# ---------- health ----------
def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


# ---------- register ----------
def test_register_success(client):
    res = client.post("/api/auth/register", json=USER)
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == USER["email"]
    assert body["role"] == "student"
    assert "password" not in body and "hashed_password" not in body  # never leak


def test_register_duplicate_email_rejected(client, registered_user):
    res = client.post("/api/auth/register", json=USER)
    assert res.status_code == 409


def test_register_duplicate_email_is_case_insensitive(client, registered_user):
    res = client.post("/api/auth/register", json={**USER, "email": "ASHA@Example.com"})
    assert res.status_code == 409


def test_register_short_password_rejected(client):
    res = client.post("/api/auth/register", json={**USER, "password": "short"})
    assert res.status_code == 422


def test_register_invalid_email_rejected(client):
    res = client.post("/api/auth/register", json={**USER, "email": "not-an-email"})
    assert res.status_code == 422


# ---------- login ----------
def test_login_success_returns_token(client, registered_user):
    res = client.post("/api/auth/login", json={"email": USER["email"], "password": USER["password"]})
    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"
    assert res.json()["access_token"]


def test_login_wrong_password_rejected(client, registered_user):
    res = client.post("/api/auth/login", json={"email": USER["email"], "password": "WrongPass999"})
    assert res.status_code == 401


def test_login_unknown_user_rejected(client):
    res = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "Whatever123"})
    assert res.status_code == 401


# ---------- protected route /me ----------
def test_me_with_valid_token(client, auth_headers):
    res = client.get("/api/auth/me", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["email"] == USER["email"]


def test_me_without_token_rejected(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_with_tampered_token_rejected(client):
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer abc.def.ghi"})
    assert res.status_code == 401

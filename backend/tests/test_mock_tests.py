from tests.conftest import USER

TEST = {
    "company": "TCS",
    "test_type": "company",
    "score": 32,
    "max_score": 40,
    "taken_on": "2026-12-05",
    "notes": "Aptitude weak",
}


def _create(client, headers, **overrides):
    return client.post("/api/mock-tests", json={**TEST, **overrides}, headers=headers)


def _second_user_headers(client):
    other = {"full_name": "Ravi Kumar", "email": "ravi@example.com", "password": "AnotherPass123"}
    client.post("/api/auth/register", json=other)
    res = client.post("/api/auth/login", json={"email": other["email"], "password": other["password"]})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


# ---------- create ----------
def test_create_test_success(client, auth_headers):
    res = _create(client, auth_headers)
    assert res.status_code == 201
    body = res.json()
    assert body["company"] == "TCS"
    assert body["percentage"] == 80.0


def test_create_requires_login(client):
    res = client.post("/api/mock-tests", json=TEST)
    assert res.status_code == 401


def test_create_score_above_max_rejected(client, auth_headers):
    res = _create(client, auth_headers, score=50, max_score=40)
    assert res.status_code == 422


def test_create_negative_score_rejected(client, auth_headers):
    assert _create(client, auth_headers, score=-1).status_code == 422


def test_create_zero_max_score_rejected(client, auth_headers):
    assert _create(client, auth_headers, max_score=0, score=0).status_code == 422


def test_create_invalid_test_type_rejected(client, auth_headers):
    assert _create(client, auth_headers, test_type="random").status_code == 422


# ---------- read ----------
def test_list_returns_only_own_tests_in_date_order(client, auth_headers):
    _create(client, auth_headers, company="B", taken_on="2026-12-07")
    _create(client, auth_headers, company="A", taken_on="2026-12-01")
    res = client.get("/api/mock-tests", headers=auth_headers)
    assert [t["company"] for t in res.json()] == ["A", "B"]


def test_get_single_test(client, auth_headers):
    test_id = _create(client, auth_headers).json()["id"]
    res = client.get(f"/api/mock-tests/{test_id}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["id"] == test_id


def test_get_missing_test_returns_404(client, auth_headers):
    assert client.get("/api/mock-tests/9999", headers=auth_headers).status_code == 404


# ---------- ownership / security ----------
def test_cannot_read_other_users_test(client, auth_headers):
    test_id = _create(client, auth_headers).json()["id"]
    other = _second_user_headers(client)
    assert client.get(f"/api/mock-tests/{test_id}", headers=other).status_code == 404


def test_other_user_list_is_empty(client, auth_headers):
    _create(client, auth_headers)
    other = _second_user_headers(client)
    assert client.get("/api/mock-tests", headers=other).json() == []


def test_cannot_delete_other_users_test(client, auth_headers):
    test_id = _create(client, auth_headers).json()["id"]
    other = _second_user_headers(client)
    assert client.delete(f"/api/mock-tests/{test_id}", headers=other).status_code == 404
    # still exists for the owner
    assert client.get(f"/api/mock-tests/{test_id}", headers=auth_headers).status_code == 200


# ---------- update / delete ----------
def test_update_test(client, auth_headers):
    test_id = _create(client, auth_headers).json()["id"]
    res = client.put(
        f"/api/mock-tests/{test_id}",
        json={**TEST, "score": 40, "max_score": 40},
        headers=auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["percentage"] == 100.0


def test_delete_test(client, auth_headers):
    test_id = _create(client, auth_headers).json()["id"]
    assert client.delete(f"/api/mock-tests/{test_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/mock-tests/{test_id}", headers=auth_headers).status_code == 404


# ---------- summary ----------
def test_summary_empty(client, auth_headers):
    body = client.get("/api/mock-tests/summary", headers=auth_headers).json()
    assert body["total_tests"] == 0
    assert body["trend"] == "not_enough_data"


def test_summary_improving_trend(client, auth_headers):
    scores = [10, 12, 30, 36]  # out of 40 -> 25%, 30%, 75%, 90%
    for i, s in enumerate(scores):
        _create(client, auth_headers, score=s, taken_on=f"2026-12-0{i + 1}")
    body = client.get("/api/mock-tests/summary", headers=auth_headers).json()
    assert body["total_tests"] == 4
    assert body["best_percentage"] == 90.0
    assert body["latest_percentage"] == 90.0
    assert body["trend"] == "improving"

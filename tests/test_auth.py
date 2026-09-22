"""Tests del blueprint de autenticación (/api/auth/*)."""


def test_register_ok(client):
    r = client.post("/api/auth/register", json={
        "username": "bob", "display_name": "Bob",
        "native_lang": "es", "target_lang": "ja",
    })
    data = r.get_json()
    assert r.status_code == 200
    assert data["ok"] is True
    assert data["username"] == "bob"
    assert data["user_id"] > 0


def test_register_short_username(client):
    r = client.post("/api/auth/register", json={"username": "x"})
    assert r.status_code == 400


def test_register_duplicate(client):
    payload = {"username": "dup", "display_name": "Dup"}
    assert client.post("/api/auth/register", json=payload).status_code == 200
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 409


def test_login_ok_and_me(client):
    client.post("/api/auth/register", json={"username": "carol"})
    r = client.post("/api/auth/login", json={"username": "carol"})
    assert r.status_code == 200
    assert r.get_json()["ok"] is True
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["username"] == "carol"


def test_login_unknown_user(client):
    r = client.post("/api/auth/login", json={"username": "nobody"})
    assert r.status_code == 404


def test_me_requires_login(client):
    assert client.get("/api/auth/me").status_code == 401


def test_logout_clears_session(user_client):
    assert user_client.get("/api/auth/me").status_code == 200
    r = user_client.post("/api/auth/logout")
    assert r.status_code == 200
    assert user_client.get("/api/auth/me").status_code == 401

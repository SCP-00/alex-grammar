"""Tests de vocabulario, leaderboard y word-bank (/api/vocab/*, /api/leaderboard, /api/word-bank)."""


def test_vocab_review_requires_login(client):
    assert client.get("/api/vocab/review").status_code == 401


def test_add_and_review_vocab(user_client):
    r = user_client.post("/api/vocab/add", json={
        "word": "arigatou", "translation": "gracias",
        "source_lang": "ja", "target_lang": "es",
    })
    assert r.status_code == 200
    assert r.get_json()["ok"] is True

    review = user_client.get("/api/vocab/review").get_json()["vocab"]
    assert any(v["word"] == "arigatou" for v in review)


def test_update_vocab_mastery(user_client):
    user_client.post("/api/vocab/add", json={"word": "sayonara", "translation": "adiós"})
    review = user_client.get("/api/vocab/review").get_json()["vocab"]
    target = next(v for v in review if v["word"] == "sayonara")
    r = user_client.post("/api/vocab/update", json={"vocab_id": target["id"], "correct": True})
    assert r.status_code == 200


def test_leaderboard(client):
    r = client.get("/api/leaderboard")
    assert r.status_code == 200
    assert "leaderboard" in r.get_json()


def test_word_bank(client):
    r = client.get("/api/word-bank")
    assert r.status_code == 200
    assert isinstance(r.get_json(), list) or "words" in r.get_json()


def test_static_index(app):
    """La home sirve el frontend (index.html) — no 404."""
    c = app.test_client()
    r = c.get("/")
    assert r.status_code == 200
    assert b"<!DOCTYPE html" in r.data or b"<html" in r.data.lower()

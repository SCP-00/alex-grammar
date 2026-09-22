"""Tests de contenido y progreso (/api/units, /api/lessons, /api/exercises, /api/progress)."""

from conftest import seed_exercise_id


def _first_unit_with_lessons(client):
    """Devuelve el id de la primera unidad que tiene lecciones sembradas."""
    for unit in client.get("/api/units").get_json()["units"]:
        lessons = client.get(f"/api/units/{unit['id']}/lessons").get_json()["lessons"]
        if lessons:
            return unit["id"]
    raise AssertionError("No se encontró ninguna unidad con lecciones")


def test_list_units(client):
    r = client.get("/api/units")
    assert r.status_code == 200
    units = r.get_json()["units"]
    assert isinstance(units, list)
    assert len(units) > 0
    assert "id" in units[0] and "name" in units[0]


def test_units_lessons(client):
    unit_id = _first_unit_with_lessons(client)
    r = client.get(f"/api/units/{unit_id}/lessons")
    assert r.status_code == 200
    lessons = r.get_json()["lessons"]
    assert isinstance(lessons, list)
    assert len(lessons) > 0


def test_get_lesson_hides_answer(client):
    unit_id = _first_unit_with_lessons(client)
    lesson_id = client.get(f"/api/units/{unit_id}/lessons").get_json()["lessons"][0]["id"]
    r = client.get(f"/api/lessons/{lesson_id}")
    assert r.status_code == 200
    body = r.get_json()
    assert "lesson" in body and "exercises" in body
    # La respuesta NO debe filtrar la respuesta correcta
    assert all("correct_answer" not in e for e in body["exercises"])


def test_get_lesson_404(client):
    assert client.get("/api/lessons/999999").status_code == 404


def test_submit_requires_login(client):
    ex_id, _ = seed_exercise_id()
    r = client.post("/api/exercises/submit", json={"exercise_id": ex_id, "answer": "x"})
    assert r.status_code == 401


def test_submit_correct(user_client):
    ex_id, correct = seed_exercise_id()
    r = user_client.post("/api/exercises/submit", json={
        "exercise_id": ex_id, "answer": correct, "time_spent_ms": 500,
    })
    data = r.get_json()
    assert r.status_code == 200
    assert data["correct"] is True
    assert data["explanation"]
    assert data["streak"] >= 0


def test_submit_incorrect(user_client):
    ex_id, correct = seed_exercise_id()
    wrong = "zzz_not_the_answer" if correct != "zzz_not_the_answer" else "yyy"
    r = user_client.post("/api/exercises/submit", json={
        "exercise_id": ex_id, "answer": wrong,
    })
    data = r.get_json()
    assert r.status_code == 200
    assert data["correct"] is False
    assert data["correct_answer"] == correct


def test_submit_unknown_exercise(user_client):
    r = user_client.post("/api/exercises/submit", json={"exercise_id": 999999, "answer": "x"})
    assert r.status_code == 404


def test_submit_missing_exercise_id(user_client):
    r = user_client.post("/api/exercises/submit", json={"answer": "x"})
    assert r.status_code == 400


def test_progress_stats(user_client):
    r = user_client.get("/api/progress/stats")
    assert r.status_code == 200
    assert isinstance(r.get_json(), dict)


def test_complete_lesson(user_client):
    unit_id = _first_unit_with_lessons(user_client)
    lesson = user_client.get(f"/api/units/{unit_id}/lessons").get_json()["lessons"][0]
    r = user_client.post("/api/progress/complete-lesson", json={"lesson_id": lesson["id"]})
    assert r.status_code == 200

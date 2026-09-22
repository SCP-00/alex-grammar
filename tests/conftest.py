"""alex-grammar — fixtures de tests.

Cada test usa una base de datos SQLite aislada en /tmp (nunca toca la
DB real de ~/.local/share/alex). Se siembran los datos por defecto
(unidades, lecciones, ejercicios) como hace el arranque normal.
"""

import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))

import database  # noqa: E402


@pytest.fixture()
def app(tmp_path):
    """App Flask con DB aislada y datos sembrados."""
    database.DB_PATH = tmp_path / "grammar_test.db"
    database.init_db()
    database.seed_default_data()

    from app import create_app

    flask_app = create_app()
    flask_app.config["TESTING"] = True
    return flask_app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def user_client(client):
    """Cliente con una sesión de usuario ya abierta."""
    r = client.post("/api/auth/register", json={
        "username": "alice",
        "display_name": "Alice",
        "native_lang": "es",
        "target_lang": "ja",
    })
    assert r.status_code == 200, r.get_json()
    return client


def seed_exercise_id():
    """Devuelve (exercise_id, correct_answer) de un ejercicio sembrado."""
    conn = database.get_db()
    row = conn.execute(
        "SELECT id, correct_answer FROM exercises ORDER BY id LIMIT 1"
    ).fetchone()
    conn.close()
    return row["id"], row["correct_answer"]

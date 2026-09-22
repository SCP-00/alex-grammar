"""alex-grammar — Content blueprint.

Unidades, lecciones, envío de ejercicios y progreso del usuario.
"""

import sys
import time
from pathlib import Path

from flask import Blueprint, jsonify, request, session

from database import (
    get_db, get_user, update_user_xp, use_heart, update_streak,
    record_exercise_result, get_lesson_exercises,
)

# ── Logging SDK compartido (ALEX) ────────────────────────────
_SHARED_DIR = Path(__file__).resolve().parent.parent.parent / "shared"
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))
try:
    from logging_sdk import get_handler
    _sdk = get_handler("grammar")
    _HAVE_SDK = True
except Exception:
    _HAVE_SDK = False

bp = Blueprint("content", __name__)


# ── Content Routes ──────────────────────────────────────
@bp.route("/api/units")
def list_units():
    user_id = session.get("user_id")

    if user_id:
        from database import get_units_by_pair
        units = get_units_by_pair(user_id)
        return jsonify({"units": units})

    conn = get_db()
    units = conn.execute("SELECT * FROM units ORDER BY sort_order").fetchall()
    conn.close()
    return jsonify({"units": [dict(u) for u in units]})


@bp.route("/api/units/<int:unit_id>/lessons")
def list_lessons(unit_id):
    user_id = session.get("user_id")
    conn = get_db()

    if user_id:
        user = get_user(user_id)
        if user:
            pair = f"{user['native_lang']}→{user['target_lang']}"
            lessons = conn.execute(
                "SELECT * FROM lessons WHERE unit_id = ? AND lang_pair = ? ORDER BY sort_order",
                (unit_id, pair)
            ).fetchall()
            conn.close()
            return jsonify({"lessons": [dict(l) for l in lessons]})

    lessons = conn.execute(
        "SELECT * FROM lessons WHERE unit_id = ? ORDER BY sort_order", (unit_id,)
    ).fetchall()
    conn.close()
    return jsonify({"lessons": [dict(l) for l in lessons]})


@bp.route("/api/lessons/<int:lesson_id>")
def get_lesson(lesson_id):
    conn = get_db()
    lesson = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    exercises = get_lesson_exercises(lesson_id)
    conn.close()
    if not lesson:
        return jsonify({"error": "Lesson not found"}), 404

    safe_exercises = []
    for e in exercises:
        safe = {k: v for k, v in e.items() if k != "correct_answer"}
        safe_exercises.append(safe)

    return jsonify({"lesson": dict(lesson), "exercises": safe_exercises})


# ── Exercise Submission ─────────────────────────────────
@bp.route("/api/exercises/submit", methods=["POST"])
def submit_exercise():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json or {}
    exercise_id = data.get("exercise_id")
    user_answer = data.get("answer", "").strip()
    time_spent_ms = data.get("time_spent_ms", 0)

    if not exercise_id:
        return jsonify({"error": "exercise_id required"}), 400

    conn = get_db()
    exercise = conn.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    conn.close()

    if not exercise:
        return jsonify({"error": "Exercise not found"}), 404

    correct_answer = exercise["correct_answer"].strip()
    is_correct = user_answer.strip() == correct_answer or user_answer.lower() == correct_answer.lower()

    record_exercise_result(user_id, exercise_id, is_correct, time_spent_ms)
    streak = update_streak(user_id)
    if _HAVE_SDK:
        _sdk.info("grammar.exercise_submit",
                  f"Ejercicio {exercise_id}: {'correcto' if is_correct else 'incorrecto'}",
                  user_id=user_id, exercise_id=exercise_id, correct=is_correct,
                  time_spent_ms=time_spent_ms)

    if not is_correct:
        heart_used = use_heart(user_id)
        if not heart_used:
            return jsonify({
                "correct": False,
                "correct_answer": correct_answer,
                "explanation": exercise["explanation"],
                "no_hearts": True,
                "streak": streak
            })

    user = get_user(user_id)

    return jsonify({
        "correct": is_correct,
        "correct_answer": correct_answer,
        "explanation": exercise["explanation"],
        "streak": streak,
        "xp": user["xp"] if is_correct else 0,
        "hearts": user["hearts"]
    })


# ── Progress Routes ─────────────────────────────────────
@bp.route("/api/progress/stats")
def progress_stats():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    from database import get_user_stats
    stats = get_user_stats(user_id)
    return jsonify(stats)


@bp.route("/api/progress/complete-lesson", methods=["POST"])
def complete_lesson():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json or {}
    lesson_id = data.get("lesson_id")
    score = data.get("score", 0)
    hearts_lost = data.get("hearts_lost", 0)

    conn = get_db()
    conn.execute("""
        INSERT INTO lesson_progress (user_id, lesson_id, completed, score, hearts_lost, completed_at)
        VALUES (?, ?, 1, ?, ?, datetime('now'))
        ON CONFLICT(user_id, lesson_id) DO UPDATE SET
            completed = 1,
            score = MAX(score, excluded.score),
            hearts_lost = excluded.hearts_lost,
            completed_at = datetime('now')
    """, (user_id, lesson_id, score, hearts_lost))
    conn.commit()
    conn.close()

    conn2 = get_db()
    lesson_row = conn2.execute("SELECT xp_reward FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    conn2.close()
    if lesson_row:
        update_user_xp(user_id, lesson_row["xp_reward"])

    return jsonify({"ok": True})

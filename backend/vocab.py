"""alex-grammar — Vocabulary + Open Data blueprint.

Repaso SRS de vocabulario, leaderboard, corazones y endpoints de datos
abiertos (word-bank, kanji, frases, conjugaciones, stats).
"""

from flask import Blueprint, jsonify, request, session

from database import (
    get_db, get_user, get_review_vocab, update_vocab_mastery,
    get_leaderboard, add_vocabulary, recharge_hearts,
)

bp = Blueprint("vocab", __name__)


# ── Vocabulary (SRS) ───────────────────────────────────
@bp.route("/api/vocab/review")
def vocab_review():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    vocab = get_review_vocab(user_id)
    return jsonify({"vocab": vocab})


@bp.route("/api/vocab/add", methods=["POST"])
def vocab_add():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json or {}
    add_vocabulary(
        user_id,
        data["word"], data["translation"],
        data.get("source_lang", "en"),
        data.get("target_lang", "ja")
    )
    return jsonify({"ok": True})


@bp.route("/api/vocab/update", methods=["POST"])
def vocab_update():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    data = request.json or {}
    update_vocab_mastery(data["vocab_id"], data["correct"])
    return jsonify({"ok": True})


# ── Leaderboard ─────────────────────────────────────────
@bp.route("/api/leaderboard")
def leaderboard():
    board = get_leaderboard()
    return jsonify({"leaderboard": board})


# ── Hearts ──────────────────────────────────────────────
@bp.route("/api/hearts/recharge", methods=["POST"])
def hearts_recharge():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401

    recharge_hearts(user_id)
    user = get_user(user_id)
    return jsonify({"hearts": user["hearts"]})


# ── Open Data API Routes ────────────────────────────
@bp.route("/api/word-bank")
def list_word_bank():
    lang = request.args.get("lang", "en")
    limit = min(int(request.args.get("limit", 100)), 500)
    search = request.args.get("q", "")
    conn = get_db()
    if search:
        words = conn.execute(
            "SELECT * FROM word_bank WHERE lang = ? AND (word LIKE ? OR translation_en LIKE ? OR translation_es LIKE ?) ORDER BY frequency_rank LIMIT ?",
            (lang, f"%{search}%", f"%{search}%", f"%{search}%", limit)
        ).fetchall()
    else:
        words = conn.execute(
            "SELECT * FROM word_bank WHERE lang = ? ORDER BY frequency_rank LIMIT ?",
            (lang, limit)
        ).fetchall()
    conn.close()
    return jsonify({"words": [dict(w) for w in words], "lang": lang, "total": len(words)})


@bp.route("/api/kanji")
def list_kanji():
    jlpt = request.args.get("jlpt")
    limit = min(int(request.args.get("limit", 100)), 500)
    search = request.args.get("q", "")
    conn = get_db()
    if search:
        kanji = conn.execute(
            "SELECT * FROM kanji WHERE character = ? OR meaning_en LIKE ? OR onyomi LIKE ? ORDER BY frequency_rank LIMIT ?",
            (search, f"%{search}%", f"%{search}%", limit)
        ).fetchall()
    elif jlpt:
        kanji = conn.execute(
            "SELECT * FROM kanji WHERE jlpt_level = ? ORDER BY frequency_rank LIMIT ?",
            (int(jlpt), limit)
        ).fetchall()
    else:
        kanji = conn.execute(
            "SELECT * FROM kanji ORDER BY frequency_rank LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return jsonify({"kanji": [dict(k) for k in kanji], "total": len(kanji)})


@bp.route("/api/sentences")
def list_sentences():
    lang = request.args.get("lang", "en")
    translation_lang = request.args.get("translation_lang", "es")
    limit = min(int(request.args.get("limit", 20)), 100)
    conn = get_db()
    sentences = conn.execute(
        "SELECT * FROM example_sentences WHERE lang = ? AND translation_lang = ? ORDER BY difficulty LIMIT ?",
        (lang, translation_lang, limit)
    ).fetchall()
    conn.close()
    return jsonify({"sentences": [dict(s) for s in sentences], "pair": f"{lang}→{translation_lang}", "total": len(sentences)})


@bp.route("/api/conjugations")
def list_conjugations():
    verb = request.args.get("verb", "")
    tense = request.args.get("tense", "")
    lang = request.args.get("lang", "es")
    conn = get_db()
    query = "SELECT * FROM verb_conjugations WHERE lang = ?"
    params = [lang]
    if verb:
        query += " AND infinitive = ?"
        params.append(verb)
    if tense:
        query += " AND tense = ?"
        params.append(tense)
    query += " ORDER BY infinitive, tense, form"
    conjugations = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify({"conjugations": [dict(c) for c in conjugations], "total": len(conjugations)})


@bp.route("/api/data/stats")
def data_stats():
    conn = get_db()
    stats = {
        "word_bank": conn.execute("SELECT COUNT(*) FROM word_bank").fetchone()[0],
        "kanji": conn.execute("SELECT COUNT(*) FROM kanji").fetchone()[0],
        "sentences": conn.execute("SELECT COUNT(*) FROM example_sentences").fetchone()[0],
        "conjugations": conn.execute("SELECT COUNT(*) FROM verb_conjugations").fetchone()[0],
        "word_bank_by_lang": {},
        "kanji_by_jlpt": {},
        "sentences_by_pair": {},
    }
    for row in conn.execute("SELECT lang, COUNT(*) as cnt FROM word_bank GROUP BY lang").fetchall():
        stats["word_bank_by_lang"][row["lang"]] = row["cnt"]
    for row in conn.execute("SELECT jlpt_level, COUNT(*) as cnt FROM kanji GROUP BY jlpt_level").fetchall():
        stats["kanji_by_jlpt"][str(row["jlpt_level"])] = row["cnt"]
    for row in conn.execute("SELECT lang || '→' || translation_lang as pair, COUNT(*) as cnt FROM example_sentences GROUP BY pair").fetchall():
        stats["sentences_by_pair"][row["pair"]] = row["cnt"]
    conn.close()
    return jsonify(stats)

"""alex-grammar — Auth blueprint.

Registro, login, sesión y logout de usuarios.
"""

import sys
from pathlib import Path

from flask import Blueprint, jsonify, request, session

from database import (
    create_user, get_user, get_user_by_username,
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

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.route("/register", methods=["POST"])
def register():
    data = request.json or {}
    username = data.get("username", "").strip()
    display_name = data.get("display_name", username)
    native_lang = data.get("native_lang", "es")
    target_lang = data.get("target_lang", "ja")

    if not username or len(username) < 2:
        return jsonify({"error": "Username must be at least 2 characters"}), 400

    user_id = create_user(username, display_name, native_lang, target_lang)
    if not user_id:
        if _HAVE_SDK:
            _sdk.warn("auth.register_failed", f"Username ya existe: {username}")
        return jsonify({"error": "Username already exists"}), 409

    session["user_id"] = user_id
    if _HAVE_SDK:
        _sdk.info("auth.register", f"Usuario registrado: {username}", user_id=user_id)
    return jsonify({"ok": True, "user_id": user_id, "username": username})


@bp.route("/login", methods=["POST"])
def login():
    data = request.json or {}
    username = data.get("username", "").strip()

    if not username:
        return jsonify({"error": "Username required"}), 400

    user = get_user_by_username(username)
    if not user:
        if _HAVE_SDK:
            _sdk.warn("auth.login_failed", f"Login fallido (usuario no existe): {username}")
        return jsonify({"error": "User not found. Register first."}), 404

    session["user_id"] = user["id"]
    if _HAVE_SDK:
        _sdk.info("auth.login", f"Login: {username}", user_id=user["id"])
    return jsonify({"ok": True, "user": user})


@bp.route("/me")
def auth_me():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Not logged in"}), 401
    user = get_user(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": user})


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})

#!/usr/bin/env python3
"""Alex Grammar — Flask Backend (modular).

Duolingo-like language learning app with SQLite, gamification, and spaced
repetition. Standalone repo — no dependencies on Alex Voice.

Módulos:
    app       — factory Flask + entrypoint (este archivo)
    database  — acceso SQLite y seed de datos por defecto
    seed_open_data — importador de datasets abiertos (kanji, frases, ...)
    auth      — blueprint de autenticación (/api/auth/*)
    content   — blueprint de unidades/lecciones/ejercicios/progreso
    vocab     — blueprint de vocabulario SRS + datos abiertos

Usage:  python3 app.py [--port 3002]
        python3 seed_open_data.py [--download] [--import-all] [--limit N]
"""

import os
import sys
import time
from pathlib import Path

from flask import Flask, g, request, send_from_directory

import auth
import content
import vocab
from database import init_db, seed_default_data

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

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


def create_app():
    """Factory: construye la app Flask y registra los blueprints."""
    app = Flask(__name__, static_folder="../frontend", static_url_path="")
    app.secret_key = "alex-grammar-secret-2026"

    # ── Middleware ───────────────────────────────────────────
    @app.before_request
    def before_request():
        g.start_time = time.time()
        import uuid
        g.request_id = uuid.uuid4().hex[:10]

    @app.after_request
    def after_request(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        # Log HTTP request con duración y estado
        if _HAVE_SDK:
            dur_ms = int((time.time() - g.start_time) * 1000) if hasattr(g, "start_time") else 0
            event = "http.request" if response.status_code < 400 else "http.error"
            _sdk.info(event, f"{request.method} {request.path} → {response.status_code}",
                      request_id=getattr(g, "request_id", None),
                      dur_ms=dur_ms, method=request.method, path=request.path,
                      status=response.status_code)
        return response

    # ── Static Files ────────────────────────────────────────
    @app.route("/")
    def index():
        return send_from_directory(str(FRONTEND_DIR), "index.html")

    @app.route("/<path:filename>")
    def serve_static(filename):
        return send_from_directory(str(FRONTEND_DIR), filename)

    # ── Blueprints ──────────────────────────────────────────
    app.register_blueprint(auth.bp)
    app.register_blueprint(content.bp)
    app.register_blueprint(vocab.bp)

    return app


app = create_app()


# ── Main ────────────────────────────────────────────────
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

    print("=" * 50)
    print("  📝 Alex Grammar — Language Learning App")
    print("=" * 50)

    # Parse --port argument or env var
    # PLAN_B_PORT lo fija el CLI `alex start grammar` (puerto canónico 3002);
    # ALEX_GRAMMAR_PORT lo fija el hub (extra_env). El default real es 3002.
    port = int(os.environ.get("ALEX_GRAMMAR_PORT")
               or os.environ.get("PLAN_B_PORT")
               or "3002")
    for i, arg in enumerate(sys.argv):
        if arg == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])

    init_db()
    seed_default_data()

    print(f"  Web UI:  http://localhost:{port}")
    print(f"  DB:      data/grammar.db")
    print(f"  Mode:    SQLite (local, no GPU needed)")
    print("=" * 50)

    if _HAVE_SDK:
        _sdk.info("server.start", f"Grammar backend en :{port}", port=port)

    app.run(host="0.0.0.0", port=port, debug=False)

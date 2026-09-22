#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
#  Alex Grammar — Setup autónomo (100% independiente, sin GPU)
#  Uso:  ./setup.sh [--check]
# ═══════════════════════════════════════════════════════════════
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
green() { echo "  ✅ $1"; }; info() { echo "  ℹ️  $1"; }; warn() { echo "  ⚠️  $1"; }

if [ "${1:-}" = "--check" ]; then
    echo "═══ Diagnóstico Alex Grammar ═══"
    [ -d "$ROOT/.venv" ] && green "venv presente" || warn "venv ausente → ./setup.sh"
    "$ROOT/.venv/bin/python" -c "import flask" >/dev/null 2>&1 && green "deps Python OK" || warn "deps incompletas → ./setup.sh"
    [ -f "$ROOT/backend/data/grammar.db" ] && green "base de datos presente" || info "DB se crea al primer arranque"
    curl -s -m 2 http://127.0.0.1:3002/ >/dev/null 2>&1 && green "servidor activo :3002" || info "servidor no activo (run.sh lo arranca)"
    exit 0
fi

echo "╔══════════════════════════════════════════════╗"
echo "║  Alex Grammar — Setup                        ║"
echo "╚══════════════════════════════════════════════╝"
if [ ! -d "$ROOT/.venv" ]; then
    info "Creando .venv..."
    python3 -m venv "$ROOT/.venv"
fi
PY="$ROOT/.venv/bin/python"
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet -r "$ROOT/requirements.txt"
green "Dependencias instaladas"
info "Sin GPU: funciona 100% en CPU (SQLite + Flask)."
echo ""
green "Setup completo. Lanza la app con:  ./run.sh"
echo "    Web UI:  http://localhost:3002"

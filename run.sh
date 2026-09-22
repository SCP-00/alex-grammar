#!/usr/bin/env bash
# Alex Grammar — Ejecutar (asume ./setup.sh ya ejecutado)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT/backend"
if [ ! -d "$ROOT/.venv" ]; then
    echo "⚙️  Primera ejecución — preparando el entorno (setup.sh)..."
    bash "$ROOT/setup.sh"
fi
echo "🚀 Alex Grammar → http://localhost:3002"
exec "$ROOT/.venv/bin/python" app.py "$@"

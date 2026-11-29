#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  echo "Falta .venv. Ejecuta primero ./scripts/install_python.sh" >&2; exit 1
fi
cd "$ROOT"
exec .venv/bin/python -m robocup_vision.webcam --model "$ROOT/models/best.pt" "$@"

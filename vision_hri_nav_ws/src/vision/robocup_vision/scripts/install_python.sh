#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: no se encontró python3" >&2; exit 1
fi
python3 -m venv .venv || {
  echo "No se pudo crear .venv. Prueba: sudo apt install python3-venv" >&2
  exit 1
}
touch .venv/COLCON_IGNORE
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
printf '\nListo. Ahora: ./scripts/check_camera.sh\n'

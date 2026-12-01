#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS="$(cd "$ROOT/../.." && pwd)"
DISTRO="${ROS_DISTRO:-lyrical}"
MODEL="${1:-$ROOT/models/best.pt}"
if [[ ! -f "/opt/ros/$DISTRO/setup.bash" ]]; then
  echo "ROS 2 todavía no está instalado. Usa ./scripts/run_webcam.sh" >&2; exit 1
fi
if [[ ! -f "$WS/install/setup.bash" ]]; then
  echo "Primero compila con ./scripts/build_ros.sh" >&2; exit 1
fi
if [[ ! -f "$MODEL" ]]; then
  echo "No existe el modelo: $MODEL" >&2; exit 1
fi
source "/opt/ros/$DISTRO/setup.bash"
source "$WS/install/setup.bash"
if [[ -f "$ROOT/.venv/bin/activate" ]]; then
  source "$ROOT/.venv/bin/activate"
fi
exec ros2 launch robocup_vision vision.launch.py model_path:="$(realpath "$MODEL")"

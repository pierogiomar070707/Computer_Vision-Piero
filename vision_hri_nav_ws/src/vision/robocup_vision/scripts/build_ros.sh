#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WS="$(cd "$ROOT/../.." && pwd)"
DISTRO="${ROS_DISTRO:-lyrical}"
if [[ ! -f "/opt/ros/$DISTRO/setup.bash" ]]; then
  echo "ROS 2 $DISTRO no está instalado en /opt/ros. Este paso es opcional por ahora." >&2
  exit 1
fi
source "/opt/ros/$DISTRO/setup.bash"
if ! command -v colcon >/dev/null 2>&1; then
  echo "Falta colcon. Instálalo antes de compilar el workspace." >&2; exit 1
fi
cd "$WS"
colcon build --symlink-install --packages-select robocup_vision
printf 'Compilación completada. Ejecuta: source %s/install/setup.bash\n' "$WS"

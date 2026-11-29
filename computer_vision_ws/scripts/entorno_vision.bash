# Cargar con: source scripts/entorno_vision.bash [humble|lyrical]
VISION_WS_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
VISION_ROS_DISTRO="${1:-${VISION_ROS_DISTRO:-}}"
if [ -z "$VISION_ROS_DISTRO" ]; then
  VISION_ROS_SETUPS=(/opt/ros/*/setup.bash)
  if [ "${#VISION_ROS_SETUPS[@]}" -eq 1 ] && [ -f "${VISION_ROS_SETUPS[0]}" ]; then
    VISION_ROS_DISTRO="$(basename "$(dirname "${VISION_ROS_SETUPS[0]}")")"
  else
    echo 'Indica la distribución: source scripts/entorno_vision.bash humble (o lyrical)'
    return 1
  fi
fi
if [ ! -f "/opt/ros/$VISION_ROS_DISTRO/setup.bash" ] ||
   [ ! -f "$VISION_WS_DIR/.venv_ros/bin/activate" ] ||
   [ ! -f "$VISION_WS_DIR/install/setup.bash" ]; then
  echo 'Falta ROS, el entorno virtual o la compilación. Sigue Modulo_A_Desde_El_ZIP.md.'
  return 1
fi
source "/opt/ros/$VISION_ROS_DISTRO/setup.bash" &&
source "$VISION_WS_DIR/.venv_ros/bin/activate" &&
source "$VISION_WS_DIR/install/setup.bash" &&
cd "$VISION_WS_DIR"

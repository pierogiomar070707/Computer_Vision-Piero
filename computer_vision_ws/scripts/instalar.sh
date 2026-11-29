#!/usr/bin/env bash
set -eo pipefail

WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VISION_DISTRO="${1:-lyrical}"
case "$VISION_DISTRO" in
    lyrical|humble) ;;
    *) echo "Uso: bash scripts/instalar.sh [lyrical|humble]"; exit 1 ;;
esac

if [[ ! -f "/opt/ros/$VISION_DISTRO/setup.bash" ]]; then
    echo "Instala ROS 2 $VISION_DISTRO antes de continuar."
    exit 1
fi
if [[ ! -s "$WS/src/robocup_vision/models/best.pt" ]]; then
    echo "Falta el peso best.pt de esta entrega en src/robocup_vision/models/."
    exit 1
fi

sudo apt update
sudo apt install -y python3-venv python3-pip python3-opencv \
    python3-colcon-common-extensions \
    "ros-$VISION_DISTRO-rclpy" "ros-$VISION_DISTRO-sensor-msgs" \
    "ros-$VISION_DISTRO-std-msgs" "ros-$VISION_DISTRO-std-srvs" \
    "ros-$VISION_DISTRO-ros2run" "ros-$VISION_DISTRO-ros2topic" \
    "ros-$VISION_DISTRO-ros2node" "ros-$VISION_DISTRO-cv-bridge" \
    "ros-$VISION_DISTRO-rqt-image-view" "ros-$VISION_DISTRO-rqt-graph"

source "/opt/ros/$VISION_DISTRO/setup.bash"
if [[ ! -d "$WS/.venv_ros" ]]; then
    /usr/bin/python3 -m venv --system-site-packages "$WS/.venv_ros"
fi
touch "$WS/.venv_ros/COLCON_IGNORE"
source "$WS/.venv_ros/bin/activate"
python -c 'import rclpy, cv_bridge'
VISION_EXTRA_REQUIREMENTS=()
if [[ "$VISION_DISTRO" == humble ]]; then
    VISION_EXTRA_REQUIREMENTS=('numpy<2' 'opencv-python==4.11.0.86')
fi
python -m pip install -r "$WS/src/robocup_vision/requirements.txt" \
    -r "$WS/src/robocup_vision/requirements-face.txt" "${VISION_EXTRA_REQUIREMENTS[@]}"
python "$WS/scripts/descargar_modelos_a.py"
python "$WS/scripts/descargar_modelos_a.py" --check
python -c "import rclpy, cv_bridge, cv2; from ultralytics import YOLO; print('Dependencias Python OK')"
cd "$WS"
python /usr/bin/colcon build --symlink-install --packages-select robocup_vision
source "$WS/install/setup.bash"
ros2 pkg executables robocup_vision
echo "Instalación completada. Continúa con docs/prueba_a_b.md."

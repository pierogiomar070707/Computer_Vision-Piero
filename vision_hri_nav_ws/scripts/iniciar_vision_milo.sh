#!/usr/bin/env bash
set -eo pipefail
workspace="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$workspace/reportes"
devices=()
display_args=()
preview=${MILO_PREVIEW:-auto}
if [[ "$preview" != auto && "$preview" != true && "$preview" != false ]]; then
    echo "MILO_PREVIEW debe ser true, false o auto." >&2
    exit 2
fi
if [[ "$preview" != false && -n "${DISPLAY:-}" && -d /tmp/.X11-unix ]]; then
    display_args+=(--env DISPLAY --env QT_X11_NO_MITSHM=1
        --mount type=bind,src=/tmp/.X11-unix,dst=/tmp/.X11-unix,readonly)
    if [[ -r "${XAUTHORITY:-$HOME/.Xauthority}" ]]; then
        display_args+=(--mount "type=bind,src=${XAUTHORITY:-$HOME/.Xauthority},dst=/tmp/milo.Xauthority,readonly"
            --env XAUTHORITY=/tmp/milo.Xauthority)
    fi
    preview=true
elif [[ "$preview" == true ]]; then
    echo "Abre una terminal del escritorio para usar el visor, o ejecuta con MILO_PREVIEW=false." >&2
    exit 2
else
    preview=false
fi
if [[ -c /dev/video0 ]]; then
    devices+=(--device /dev/video0 --group-add "$(stat -c %g /dev/video0)")
fi
docker run --rm --name milo-vision-prueba --network host --ipc host \
    --env ROS_DOMAIN_ID=73 --env "MILO_PREVIEW=$preview" \
    --env "MILO_CAMERA_TOPIC=${MILO_CAMERA_TOPIC:-/camera/image_raw}" \
    --env "MILO_CAMERA_SIM_TIME=${MILO_CAMERA_SIM_TIME:-false}" "${devices[@]}" "${display_args[@]}" \
    --mount "type=bind,src=$workspace/src/vision,dst=/vision,readonly" \
    --entrypoint bash milo:humble -c '
    set -e
    source /opt/ros/humble/setup.bash
    cd /tmp
    colcon build --base-paths /vision --packages-select robocup_vision
    source install/setup.bash
    exec ros2 launch robocup_vision milo_vision.launch.py "preview:=$MILO_PREVIEW" \
        "camera_topic:=$MILO_CAMERA_TOPIC" "camera_sim_time:=$MILO_CAMERA_SIM_TIME"
' 2>&1 | tee "$workspace/reportes/vision.log"

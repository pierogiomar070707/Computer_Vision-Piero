#!/usr/bin/env bash
set -euo pipefail
workspace="$(cd "$(dirname "$0")/.." && pwd -P)"
destino="$HOME/vision_hri_nav_ws"
milo="$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws"
revision=5da11d5bacb46239a00a28e6a47386bfe790adb5
modo="${1:-}"
if [[ -n "$modo" && "$modo" != --preparar-sin-docker ]]; then
    echo "Uso: bash scripts/instalar_workspace_milo.sh [--preparar-sin-docker]" >&2
    exit 2
fi

if [[ -e "$destino" || -L "$destino" ]]; then
    if [[ "$(realpath "$destino")" != "$workspace" ]]; then
        echo "Ya existe $destino. Conserva esa copia con otro nombre antes de instalar." >&2
        exit 1
    fi
else
    ln -s "$workspace" "$destino"
fi

if [[ ! -e "$milo" ]]; then
    mkdir -p "$(dirname "$milo")"
    git init -q "$milo"
    git -C "$milo" remote add origin https://github.com/Ivan1721/milo_ws.git
fi
if ! git -C "$milo" rev-parse --verify HEAD >/dev/null 2>&1; then
    git -C "$milo" fetch --depth=1 origin "$revision"
    git -C "$milo" checkout --detach "$revision"
fi
if [[ "$(git -C "$milo" rev-parse HEAD)" != "$revision" ]]; then
    echo "La copia de Milo en $milo tiene otra revisión. Conserva esa copia con otro nombre y repite." >&2
    exit 1
fi
if ! git -C "$milo" diff --quiet HEAD --; then
    echo "La copia de Milo tiene cambios locales. Conserva esa copia con otro nombre y repite." >&2
    exit 1
fi

python3 "$workspace/scripts/descargar_modelos_a.py"
modelos="$workspace/src/vision/robocup_vision/models"
cp -- "$workspace/../computer_vision_ws/src/robocup_vision/models/best.pt" "$modelos/best.pt"
chmod a+r "$modelos/"*.onnx
printf '%s  %s\n' fde1b57d0b4d875103b39648e62e8944f3e82afd73ef1c86cb14226f22b91e46 "$modelos/best.pt" | sha256sum -c -

piper="$workspace/src/hri/models/piper"
mkdir -p "$piper" "$workspace/reportes"
voz_url=https://huggingface.co/rhasspy/piper-voices/resolve/375a0fe641dea077c2a47b4e9a056d6da521eed3/en/en_US/lessac/medium
descargar_voz() {
    local archivo="$1" sha="$2" temporal
    if printf '%s  %s\n' "$sha" "$piper/$archivo" | sha256sum -c --status >/dev/null 2>&1; then
        return
    fi
    temporal="$(mktemp "$piper/.descarga.XXXXXX")"
    if curl -fLsS --retry 2 "$voz_url/$archivo" -o "$temporal" &&
       printf '%s  %s\n' "$sha" "$temporal" | sha256sum -c --status; then
        mv "$temporal" "$piper/$archivo"
    else
        rm -f "$temporal"
        echo "Falló la descarga o la verificación de $archivo" >&2
        return 1
    fi
}
descargar_voz en_US-lessac-medium.onnx 5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f
descargar_voz en_US-lessac-medium.onnx.json efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0

if [[ "$modo" != --preparar-sin-docker ]]; then
    docker info >/dev/null
    docker compose version
    if ! docker image inspect milo:humble >/dev/null 2>&1; then
        (cd "$milo" && ./sim.sh imagen)
    fi
    docker run --rm --entrypoint bash milo:humble -c '
        set -e
        source /opt/ros/humble/setup.bash
        python3 -c "import cv2, cv_bridge, rclpy, ultralytics; from PyQt5 import QtWidgets"
        ros2 pkg prefix nav2_behaviors
    '
fi
echo "Workspace preparado en $destino"

#!/usr/bin/env bash
set -euo pipefail
workspace="$(cd "$(dirname "$0")/.." && pwd)"
socket="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/pulse/native"
models="$workspace/src/hri/models"
check_only="${1:-}"
if [[ -n "$check_only" && "$check_only" != --dispositivos && "$check_only" != --fondo ]]; then
    echo "Uso: bash scripts/iniciar_voz_milo.sh [--dispositivos|--fondo]" >&2
    exit 2
fi
if [[ ! -S "$socket" ]]; then
    echo "No encuentro el socket de audio en $socket. Ejecuta desde tu sesión de escritorio." >&2
    exit 1
fi
if ! docker image inspect milo:humble-voz >/dev/null 2>&1; then
    docker build -t milo:humble-voz -f "$workspace/docker/voz_milo.Dockerfile" "$workspace"
fi
audio_args=(--network host --ipc host --user "$(id -u):$(id -g)"
    --env HOME=/tmp --env ROS_DOMAIN_ID=73 --env PULSE_SERVER=unix:/tmp/milo-pulse
    --env PULSE_SINK --env PULSE_SOURCE
    --mount "type=bind,src=$socket,dst=/tmp/milo-pulse,readonly")
if [[ "$check_only" == --dispositivos ]]; then
    docker run --rm "${audio_args[@]}" --entrypoint bash milo:humble-voz -ec '
        pactl info | grep -E "Default Sink|Default Source"
        pactl list short sinks
        pactl list short sources
        python3 -c "import sounddevice as sd; print(sd.query_devices())"
    '
    exit
fi

container=milo-voz-prueba
if [[ "$check_only" == --fondo ]]; then
    case "$(docker inspect --format '{{.State.Status}}' "$container" 2>/dev/null || true)" in
        running) echo "La voz ya está iniciada. Comprobando los nodos." ;;
        exited|created) docker rm "$container" >/dev/null ;;
    esac
fi

voz=en_US-lessac-medium.onnx
if [[ ! -s "$models/piper/$voz" || ! -s "$models/piper/$voz.json" ]]; then
    mkdir -p "$models/piper"
    base=https://huggingface.co/rhasspy/piper-voices/resolve/375a0fe641dea077c2a47b4e9a056d6da521eed3/en/en_US/lessac/medium
    for file in "$voz" "$voz.json"; do
        curl -fLsS --retry 2 "$base/$file" -o "$models/piper/$file.tmp"
        mv "$models/piper/$file.tmp" "$models/piper/$file"
    done
fi
vosk=vosk-model-small-en-us-0.15
if [[ ! -s "$models/vosk/$vosk/am/final.mdl" ]]; then
    tmp="$(mktemp -d)"
    trap 'rm -rf -- "$tmp"' EXIT
    curl -fLsS --retry 2 "https://alphacephei.com/vosk/models/$vosk.zip" -o "$tmp/modelo.zip"
    printf '%s  %s\n' 30f26242c4eb449f948e42cb302dd7a686cb29a3423a8367f99ff41780942498 "$tmp/modelo.zip" | sha256sum -c -
    mkdir -p "$models/vosk"
    unzip -oq "$tmp/modelo.zip" -d "$models/vosk"
fi

mkdir -p "$workspace/reportes"
launch=(--init --name "$container" "${audio_args[@]}" \
    --env HRI_MODELS_DIR=/hri-src/models \
    --mount "type=bind,src=$workspace/src/hri,dst=/hri-src,readonly" \
    --entrypoint bash milo:humble-voz -c '
    set -e
    pactl info | grep -E "Default Sink|Default Source"
    source /opt/ros/humble/setup.bash
    cd /tmp
    colcon build --base-paths /hri-src --packages-up-to hri_speech
    source install/setup.bash
    exec ros2 launch hri_speech voz_milo.launch.py
')

if [[ "$check_only" != --fondo ]]; then
    docker run --rm "${launch[@]}" 2>&1 | tee "$workspace/reportes/voz.log"
    exit
fi

if [[ "$(docker inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" != true ]]; then
    docker run -d "${launch[@]}" >/dev/null
fi
echo "Esperando a que Milo prepare el audio."
for ((segundo=0; segundo<120; segundo++)); do
    if ! docker logs "$container" >"$workspace/reportes/voz.log" 2>&1; then
        break
    fi
    if grep -q 'stt_node listo' "$workspace/reportes/voz.log" &&
       grep -q 'tts_node listo' "$workspace/reportes/voz.log" &&
       grep -q 'Diálogo de voz listo' "$workspace/reportes/voz.log"; then
        echo "LISTO: voz de Milo activa."
        exit 0
    fi
    if [[ "$(docker inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" != true ]]; then
        docker logs "$container" >"$workspace/reportes/voz.log" 2>&1 || true
        break
    fi
    sleep 1
done
echo "La voz no quedó lista. Revisa $workspace/reportes/voz.log." >&2
exit 1

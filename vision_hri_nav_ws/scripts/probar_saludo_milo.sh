#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p reportes
docker exec -i milo-voz-prueba bash -s 2>&1 <<'PRUEBA' | tee -a reportes/saludo.log
set -eo pipefail
source /opt/ros/humble/setup.bash
salida=${PULSE_SINK:-$(pactl get-default-sink)}
echo "Probando el parlante en $salida"
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
# El monitor mide la salida del escritorio. El micrófono no participa.
timeout 24 parec --device="$salida.monitor" --raw --format=s16le --channels=1 --rate=16000 > "$tmp" &
monitor=$!
trap 'kill "$monitor" 2>/dev/null || true; rm -f "$tmp"' EXIT
sleep 1
timeout 15 ros2 topic pub --once /hri/say std_msgs/msg/String '{data: "Hello, I am Milo."}'
sleep 3
kill "$monitor" 2>/dev/null || true
wait "$monitor" || true
python3 - "$tmp" <<'PY'
import numpy as np
import sys
audio = np.fromfile(sys.argv[1], dtype=np.int16)
if np.count_nonzero(np.abs(audio.astype(int)) > 150) < 800:
    sys.exit("SIN SEÑAL: comprueba la salida y el volumen en Configuración → Sonido.")
print("SEÑAL DETECTADA en la salida. ¿Escuchaste el saludo por el parlante?")
PY
PRUEBA

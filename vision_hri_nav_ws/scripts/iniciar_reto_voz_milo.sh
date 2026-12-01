#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
    1) solo_primero=true ;;
    2) solo_primero=false ;;
    *) echo "Uso: bash scripts/iniciar_reto_voz_milo.sh 1|2" >&2; exit 2 ;;
esac
docker cp src/hri/hri_orchestrator/config/casa_lugares.yaml milo:/tmp/milo-lugares-prueba.yaml
docker exec -i milo bash -lc 'source /opt/ros/humble/setup.bash && python3 -' < scripts/verificar_puerta_gazebo.py
docker exec milo-hri-prueba bash -ec '
    source /opt/ros/humble/setup.bash
    nodo=/task_orchestrator_node
    if ! timeout 10 ros2 param set "$nodo" solo_primer_invitado "$1" ||
       ! timeout 10 ros2 param get "$nodo" solo_primer_invitado | grep -Fxiq "Boolean value is: $1"; then
        echo "PENDIENTE: comprueba que el orquestador del paso 6 siga abierto." >&2
        exit 1
    fi
    timeout 12 ros2 topic pub --once /orquestador/iniciar std_msgs/msg/Bool "{data: true}"
' bash "$solo_primero"
echo "Inicio enviado para $1 invitado(s). Espera «reto terminado» antes de repetir desde esta terminal."

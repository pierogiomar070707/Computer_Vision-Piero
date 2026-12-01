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
docker exec -i milo-hri-prueba bash -ec 'source /opt/ros/humble/setup.bash && exec python3 - "$1"' bash "$solo_primero" <<'PYROS'
import sys
import rclpy
from std_srvs.srv import SetBool

rclpy.init()
node = rclpy.create_node('inicio_por_voz')
client = node.create_client(SetBool, '/orquestador/iniciar_ronda')
if not client.wait_for_service(timeout_sec=20):
    sys.exit('PENDIENTE: abre el orquestador actualizado del paso 6.')
future = client.call_async(SetBool.Request(data=sys.argv[1] == 'true'))
rclpy.spin_until_future_complete(node, future, timeout_sec=15)
if not future.done():
    sys.exit('Sin confirmación. Revisa el estado del orquestador antes de repetir.')
respuesta = future.result()
if not respuesta.success:
    sys.exit(respuesta.message)
print('CONFIRMADO: el orquestador aceptó la ronda. Espera «reto terminado» antes de repetir.')
rclpy.shutdown()
PYROS

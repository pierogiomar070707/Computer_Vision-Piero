#!/usr/bin/env bash
set -euo pipefail

docker info >/dev/null
containers="$(docker ps --format '{{.Names}}')"

if grep -Fxq milo <<< "$containers"; then
    compose_files="$(docker inspect milo --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}')"
    if [[ "$compose_files" != */milo_ws/docker/compose.yaml* || "$compose_files" == *compose.robot* ]]; then
        echo "El contenedor milo no se identificó como la simulación de esta guía. Se dejó abierto." >&2
        exit 1
    fi
fi

for container in milo-voz-prueba milo-vision-prueba milo-hri-prueba milo; do
    if grep -Fxq "$container" <<< "$containers"; then
        echo "Deteniendo $container..."
        docker stop "$container" >/dev/null
    fi
done

if pgrep -a -x gzserver; then
    echo "Queda un Gazebo fuera de esta prueba. Ciérralo desde la terminal donde lo abriste antes de reiniciar." >&2
    exit 1
fi

echo "Prueba detenida. Puedes cerrar las terminales anteriores y volver a la terminal 1 de la guía."

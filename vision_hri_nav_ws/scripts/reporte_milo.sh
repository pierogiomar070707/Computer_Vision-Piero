#!/usr/bin/env bash
set -u

workspace="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
milo="${MILO_WS:-$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws}"
logs="$workspace/reportes"
mkdir -p "$logs" || exit 1
report="$(mktemp "$logs/milo-$(date +%Y%m%d-%H%M%S)-XXXXXX.txt")" || exit 1

check() {
    local label="$1" status
    shift
    printf '\n--- %s ---\n' "$label"
    if [[ "$1" == ros ]]; then
        shift
        ros "$@" 2>&1
    else
        timeout 9s "$@" 2>&1
    fi
    status=$?
    printf '[salida=%s]\n' "$status"
}

{
    printf 'Reporte de simulación HRI + Nav2 de Milo\n'
    date --iso-8601=seconds
    printf 'Resultado observado: %s\n' "${*:-sin nota}"
    printf 'Dominio esperado: 73\n'
    check 'Docker' docker info --format '{{.ServerVersion}}'
    check 'Imagen Humble' docker image inspect milo:humble --format '{{.Id}}'
    check 'Rama de Milo' git -C "$milo" status --short --branch
    check 'Commit de Milo' git -C "$milo" log -1 --format='%h %s'
    check 'Mapa de simulación' ls -l "$milo/ros2_ws/src/andesrobot_slam/maps/casa.yaml"
    for container in milo milo-hri-prueba milo-vision-prueba milo-voz-prueba; do
        check "Estado de $container" docker inspect "$container" \
            --format '{{.State.Status}} | imagen={{.Config.Image}} | red={{.HostConfig.NetworkMode}}'
        check "Dominio de $container" docker exec "$container" printenv ROS_DOMAIN_ID
        check "Procesos de $container" docker top "$container" -eo pid,comm
    done

    probe=''
    for container in milo-hri-prueba milo; do
        if timeout 5s docker exec "$container" true >/dev/null 2>&1; then
            probe="$container"
            break
        fi
    done
    if [[ -n "$probe" ]]; then
        ros() {
            timeout 9s docker exec "$probe" bash -c 'source /opt/ros/humble/setup.bash && exec "$@"' bash "$@"
        }
        check 'Nodos visibles' ros ros2 node list
        check 'Clientes y servidores de Nav2' ros ros2 action info /navigate_to_pose
        check 'Estado de bt_navigator' ros ros2 lifecycle get /bt_navigator
        check 'DWB FollowPath critics' ros ros2 param get /controller_server FollowPath.critics
        check 'Pose inicial de AMCL' ros ros2 param get /amcl set_initial_pose
        check 'Reloj de Gazebo' ros timeout 6s ros2 topic echo /clock --once
        check 'Último estado de la acción Nav2' ros timeout 6s ros2 topic echo \
            /navigate_to_pose/_action/status action_msgs/msg/GoalStatusArray --once --qos-durability transient_local
        check 'Orquestador compilado' docker exec milo-hri-prueba test -f /tmp/hri_ws/install/setup.bash
    else
        printf '\nDiagnóstico ROS omitido: los contenedores de prueba no están corriendo.\n'
    fi

    if [[ -f "$logs/navegacion.log" ]]; then
        printf '\n--- Hitos de arranque de Gazebo y Nav2 ---\n'
        grep -E 'Successfully spawned entity|Spawn status|Setting pose|Managed nodes are active|No critics defined|Parameter file path' \
            "$logs/navegacion.log" | head -n 25
    fi

    if docker inspect milo-voz-prueba >/dev/null 2>&1; then
        printf '\n--- Últimas 100 líneas del contenedor de voz ---\n'
        docker logs --tail 100 milo-voz-prueba
    fi

    for log in navegacion compilacion-milo compilacion-hri equipos orquestador estado pedido vision voz; do
        if [[ -f "$logs/$log.log" ]]; then
            printf '\n--- Últimas 100 líneas de %s.log ---\n' "$log"
            tail -n 100 "$logs/$log.log"
        fi
    done
} > "$report" 2>&1

printf 'Adjunta este archivo al chat:\n%s\n' "$report"

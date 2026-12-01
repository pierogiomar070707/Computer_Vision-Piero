# Primera prueba de HRI y Navegación con Milo

En esta prueba, el orquestador de HRI recibe texto, pide una meta a Nav2 y espera el resultado. **Milo se mueve en Gazebo.** Usamos respuestas manuales para STT, LLM y BERT, y el simulador de HRI para Visión y Garra. El micrófono y el parlante se prueban en otra etapa.

## 0. Empezar de cero o recuperar una prueba que falló

Abre **una terminal nueva del PC** con **Ctrl+Alt+T**. Copia y pega este bloque completo, incluso si dejaste otras terminales ocupadas con Gazebo, HRI o un monitor de ROS:

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/detener_prueba_milo.sh
```

El bloque detiene los contenedores de esta prueba y con ellos salen Gazebo, RViz, Nav2, HRI y sus monitores. Tus archivos y reportes quedan guardados. Si concluye con «Prueba detenida», puedes cerrar las ventanas o pestañas de la prueba anterior. Luego sigue desde el apartado 1. Si indica que queda otro Gazebo o que no pudo identificar la simulación, resuelve primero el mensaje que imprime.

## 1. Preparación en el PC

Ejecuta todo desde una sesión de escritorio. La prueba utiliza Docker y la imagen local `milo:humble`. Usa el dominio ROS **73** en todas las terminales de esta guía y resérvalo para esta simulación. Sigue el orden de las terminales.

La copia del laboratorio ya apunta al [repositorio de Milo](https://github.com/Ivan1721/milo_ws) y está en la rama `brazo`, commit `5da11d5`. Esta guía usa esa revisión local para que los comandos sean reproducibles. En GitHub, [`brazo`](https://github.com/Ivan1721/milo_ws/tree/df209b1ed5e7adf51024ae44b2509b082443d403) contiene cambios posteriores de brazo real y visión. [`integracion`](https://github.com/Ivan1721/milo_ws/tree/193078c28473f954a037cb945791d041310cf4ba) documenta el robot real e incluye un puente de navegación y conexiones con el brazo. Revisaremos esos contratos al conectar Garra. Puedes ejecutar la prueba con tu checkout actual sin cambiar de rama.

```bash
mkdir -p "$HOME/vision_hri_nav_ws/reportes"
docker info --format '{{.ServerVersion}}'
docker image inspect milo:humble --format '{{.Id}}'
docker ps --format '{{.Names}}'
```

Para esta guía, haz las pruebas únicamente en Gazebo. Si entre los contenedores activos aparece `milo` o `milo-hri-prueba` de un intento anterior, regresa al apartado 0.

**Si salió bien**, verás una versión de Docker (por ejemplo `29.1.3`), una línea que empieza con `sha256:` y volverás al prompt `piero@ubuntu-piero:~$`. Si después del SHA no hay nombres de contenedores, la prueba anterior está detenida y puedes seguir.

**Si aparece `No such image`**, construye la imagen y repite solo este apartado:

```bash
cd "$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws"
./sim.sh imagen
docker image inspect milo:humble --format '{{.Id}}'
```

**Si Docker dice `Cannot connect to the Docker daemon`**, comprueba el servicio en Ubuntu con `systemctl is-active docker`. Si devuelve `inactive`, usa `sudo systemctl start docker` y repite `docker info`. Si dice `permission denied`, ejecuta `id -nG` para comprobar tu acceso al grupo `docker`. Si el grupo falta y administras este PC, `sudo usermod -aG docker "$USER"` lo agrega. Cierra sesión en Ubuntu y vuelve a entrar para aplicar el cambio.

## 2. Terminal 1 · Gazebo, AMCL, Nav2 y RViz

La revisión local abrió Gazebo, pero el launch dejó fuera el YAML de Nav2. El controlador falló con `No critics defined for FollowPath` y AMCL quedó sin pose inicial. Este arranque pasa el YAML explícitamente. Si ya intentaste arrancar Gazebo en esta sesión, aplica el reinicio del apartado 0 antes de repetir este bloque. El arranque se ejecuta una sola vez.

```bash
mkdir -p "$HOME/vision_hri_nav_ws/reportes"
cd "$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws"
export ROS_DOMAIN_ID=73
source docker/lib.sh
milo_init sim nav
milo_up
if docker top milo -eo pid,comm | grep -q '[g]zserver'; then
  echo "Ya hay un Gazebo en el contenedor milo. Aplica el reinicio del apartado 0."
else
  set -o pipefail
  docker exec -it milo bash -lc '
  set -e
  source /opt/ros/humble/setup.bash
  source /ros2_ws/install/setup.bash
  exec ros2 launch andesrobot_bringup sim_navigation.launch.py \
    map:=/ros2_ws/src/andesrobot_slam/maps/casa.yaml \
    mundo:=robocup_casa x:=-6.5 y:=-1.862 yaw:=0.0 \
    params_file:=/ros2_ws/src/andesrobot_navigation/config/nav2_params.yaml
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/navegacion.log" | awk '
    { print; fflush() }
    /Successfully spawned entity/ { robot = 1 }
    /lifecycle_manager_navigation.*Managed nodes are active/ { nav = 1 }
    robot && nav && !listo {
      print ""
      print "LISTO: Milo fue creado y Nav2 está activo."
      print "Deja esta terminal abierta. Si Milo aparece en RViz, abre la terminal 2."
      print ""
      fflush()
      listo = 1
    }
  '
fi
```

**Si salió bien**, la terminal imprime `LISTO: Milo fue creado y Nav2 está activo.` El bloque busca tanto la creación del robot como la activación de Nav2. Deja esta terminal abierta. Si ves a Milo ubicado en RViz, abre la terminal 2. Milo espera una meta antes de moverse.

Pueden aparecer avisos transitorios de audio, lidar o transformaciones mientras Gazebo crea el robot. Si ves `LISTO` y la simulación se ve bien, continúa. Si los avisos se repiten o Milo no aparece en el mapa, usa la comprobación auxiliar.

**Si faltan paquetes**, ve a la compilación del apartado 9 y vuelve a ejecutar solo esta terminal. **Si aparece `Entity [andesrobot] already exists`**, usa el reinicio del apartado 0 porque hay una simulación duplicada.

**Si el log dice `Robot is out of bounds of the costmap!`**, comprueba si la creación del robot quedó más arriba:

```bash
grep -E 'Successfully spawned entity|Setting pose|Managed nodes are active' \
  "$HOME/vision_hri_nav_ws/reportes/navegacion.log"
```

La posición anterior (`x=-7.2`) dejaba el lidar al borde del mapa. El bloque actualizado usa `x=-6.5` para la aparición y el bloque auxiliar usa la misma coordenada para AMCL. Si ya arrancaste con la pose anterior, pulsa **Ctrl+C** en la terminal 1 y vuelve a ejecutar solo su bloque actualizado una vez que el proceso `gzserver` haya salido. Puedes dejar HRI abierto. Si el proceso sigue activo, usa el apartado 0. Cambiar solo la pose de AMCL dejaría al robot en un lugar distinto en Gazebo.

### Comprobación auxiliar · Si no aparece el mensaje LISTO

Deja abierta la terminal 1. Si su último mensaje importante es `Managed nodes are active`, es buena señal. Unas pocas líneas de RViz sobre mensajes antiguos de `odom` o `laser` pueden aparecer al arrancar. Milo se queda quieto hasta recibir una meta.

Abre una **terminal auxiliar del PC** y ejecuta este bloque. El mensaje `LISTO` confirma el estado real de Nav2, además de lo que viste en el log.

```bash
docker exec milo bash -lc '
  source /opt/ros/humble/setup.bash || exit 1
  estado=$(timeout 8 ros2 lifecycle get /bt_navigator 2>&1)
  accion=$(timeout 8 ros2 action info /navigate_to_pose 2>&1)
  printf "%s\n%s\n" "$estado" "$accion"

  if grep -Fxq "active [3]" <<< "$estado" &&
     grep -Fxq "Action servers: 1" <<< "$accion" &&
     grep -Eq "^[[:space:]]+/bt_navigator[[:space:]]*$" <<< "$accion"; then
    echo "LISTO: Nav2 está activo y tiene un servidor. Si Milo aparece en el mapa de RViz, sigue a la terminal 2."
  else
    echo "PENDIENTE: todavía no abras la terminal 2. Revisa el resultado anterior y repite esta comprobación." >&2
    exit 1
  fi
'
```

**Si dice `LISTO` y Milo está ubicado en el mapa**, continúa al apartado 3, **terminal 2**. Puedes cerrar la terminal auxiliar. **Si dice `PENDIENTE`**, espera unos segundos y repite solo este bloque. Si persiste o RViz dice `Frame [map] does not exist`, usa el diagnóstico a continuación.

### Solo si falta la pose · Inicializar AMCL

Con la terminal 1 abierta, espera los mensajes `Successfully spawned entity` y `Managed nodes are active` del gestor de navegación. Si RViz ya muestra a Milo en el mapa, basta con verificar Nav2. Si AMCL sigue pidiendo una pose, usa el bloque completo desde otra terminal del PC. La pose coincide con la posición de aparición en la casa de Gazebo.

```bash
docker exec -it milo bash -lc '
  set -e
  source /opt/ros/humble/setup.bash
  timeout 10 ros2 topic pub --once /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
    "{header: {frame_id: map}, pose: {pose: {position: {x: -6.5, y: -1.862}, orientation: {w: 1.0}}}}"
  timeout 8 ros2 lifecycle get /bt_navigator
  ros2 action info /navigate_to_pose
'
```

Si todavía se está inicializando, repite solo las comprobaciones `ros2 lifecycle get /bt_navigator` y `ros2 action info /navigate_to_pose` dentro del contenedor. Continúa cuando veas `active [3]`, un servidor de Nav2 y Milo ubicado sobre el mapa en RViz.

**Si la acción tiene cero servidores o Nav2 sigue `unconfigured`**, revisa primero el último error de navegación desde una terminal del PC:

```bash
grep -E 'ERROR|FATAL|Parameter file path|No critics'   "$HOME/vision_hri_nav_ws/reportes/navegacion.log" | tail -n 15
```

Si aparece `No critics defined`, vuelve a copiar el bloque completo de la terminal 1, incluido `params_file:=...`. Antes, detén con **Ctrl+C** ese launch y verifica con `docker top milo -eo pid,comm` que `gzserver` haya salido. Si el único problema es `Frame [map] does not exist` y el robot ya fue creado, repite el bloque auxiliar de pose inicial.

## 3. Terminal 2 · Compilar HRI y arrancar el simulador de equipos

Desde una terminal normal del PC:

```bash
docker run --detach --rm --name milo-hri-prueba \
  --network host --ipc host \
  --env ROS_DOMAIN_ID=73 --env ROS_LOCALHOST_ONLY=0 \
  --mount "type=bind,source=$HOME/vision_hri_nav_ws/src/hri,target=/hri-src,readonly" \
  --workdir /tmp --entrypoint /bin/bash milo:humble \
  -c 'mkdir -p /tmp/hri_ws && exec sleep infinity'
```

Compila dentro del contenedor:

```bash
set -o pipefail
docker exec -it milo-hri-prueba bash -lc '
  set -e
  source /opt/ros/humble/setup.bash
  cd /tmp/hri_ws
  colcon build --base-paths /hri-src/hri_orchestrator --packages-select hri_orchestrator
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/compilacion-hri.log"
```

**Si salió bien**, `docker run` imprime un ID largo y la compilación termina con `Summary: 1 package finished`. **Si el nombre del contenedor ya está en uso**, comprueba si puedes reutilizarlo con `docker exec milo-hri-prueba printenv ROS_DOMAIN_ID`. Si devuelve `73`, omite el bloque de creación y ejecuta directamente el de compilación. Si el contenedor pertenece a esta prueba pero está detenido o tiene otro dominio, ejecuta `docker rm -f milo-hri-prueba` y vuelve a ejecutar solo los bloques de la terminal 2. Si la compilación falla, comparte el reporte del apartado 7 antes de tocar Gazebo.

**Obligatorio para completar el pedido de HRI + Navegación.** Arranca los proveedores simulados de Visión y Garra y deja abierta la terminal 2. Sus respuestas permiten al orquestador registrar al invitado, confirmar la detección del objeto y simular el agarre.

**Opcional si solo vas a comprobar Gazebo y Nav2.** Puedes omitir este bloque si te limitas a comprobar el arranque o a enviar una meta desde RViz. Para continuar con el pedido de HRI, ejecuta este bloque primero.

**Configuración obligatoria para esta prueba integrada.** El parámetro `simular_navegacion:=false` deja `/navigate_to_pose` a cargo de Nav2.

```bash
set -o pipefail
docker exec -it milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash
  source /tmp/hri_ws/install/setup.bash
  exec ros2 run hri_orchestrator simulador_equipos --ros-args \
    -p simular_navegacion:=false
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/equipos.log"
```

Deja este comando corriendo. Los logs de esta terminal deben mostrar el registro y las operaciones simuladas de Visión y Garra.

**Si el simulador arrancó**, aparece `simulador de Vision y Garra listo`. Al comienzo se queda esperando solicitudes. **Si dice `Package 'hri_orchestrator' not found` o falta `install/setup.bash`**, repite la compilación de la terminal 2 y luego su bloque de arranque.

## 4. Terminal 3 · Orquestador de HRI

```bash
set -o pipefail
docker exec -it milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash
  source /tmp/hri_ws/install/setup.bash
  exec ros2 run hri_orchestrator task_orchestrator_node --ros-args \
    -p use_sim_time:=true -p esperar_timbre:=false -p intentos:=1 \
    -p waypoint_puerta:=puerta_sim
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/orquestador.log"
```

Debe aparecer `task_orchestrator_node listo`. El reto queda esperando el mensaje de inicio.

**Si falla**, corrige según el mensaje. Para `No such container`, vuelve al bloque de creación de la terminal 2. Para un error de paquete o archivo `setup.bash`, repite la compilación de la terminal 2 y después vuelve a pegar solo el bloque de la terminal 3. Puedes dejar Gazebo abierto.

## 5. Terminal 4 · Monitorear el reto

Desde una terminal normal del PC:

```bash
docker exec -it milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash
  exec ros2 topic echo /orquestador/estado
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/estado.log"
```

También puedes seguir el log en la terminal 3. La prueba usa el reloj de Gazebo para que las metas de HRI se publiquen en el mismo tiempo que Nav2.

**Si salió bien**, esta terminal queda esperando sin mostrar estados hasta que inicies el reto. Eso es normal. Si cerraste el monitor, vuelve a pegar el bloque en una terminal del PC. Si arrancaste el monitor en un contenedor y el comando `docker` no existe ahí, escribe `exit` para volver al PC antes de pegarlo.

## 6. Terminal 5 · Enviar el pedido de prueba

Deja abiertas las terminales 1 a 4. Abre **una nueva terminal del PC** con **Ctrl+Alt+T**. Esta será la terminal 5. Pega un bloque a la vez y espera el resultado antes de pasar al siguiente.

### 6.1. Comprobar que están listos Nav2 y HRI

Pega este bloque en la terminal 5:

```bash
docker exec milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash
  timeout 8 ros2 lifecycle get /bt_navigator
  timeout 8 ros2 action info /navigate_to_pose
  timeout 8 ros2 node list
'
```

**Puedes seguir** si ves `active [3]`, **un servidor** de la acción llamado `/bt_navigator` y los nodos `/simulador_equipos` y `/task_orchestrator_node`.

- Si falta `/bt_navigator` o aparece inactivo, usa la comprobación auxiliar del apartado 2.
- Si el simulador aparece como servidor de navegación, reinicia solo la terminal 2 con `simular_navegacion:=false`.
- Si falta `/simulador_equipos`, vuelve al bloque de arranque de la terminal 2. Si falta `/task_orchestrator_node`, vuelve a ejecutar el bloque de la terminal 3.
- Si Docker indica que falta `milo-hri-prueba`, vuelve al bloque de creación de la terminal 2.

### 6.2. Enviar el pedido y mirar el resultado

Pega **una sola vez** en la misma terminal 5 del PC. El script hace de dos invitados. Alex pide una taza y Sam pide un tazón. También simula las respuestas de LLM y BERT cuando el orquestador las solicita.

```bash
cd "$HOME/vision_hri_nav_ws"
set -o pipefail
docker exec -i milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash && exec python3 -u -
' < scripts/pedido_prueba_milo.py 2>&1 | tee reportes/pedido.log
```

La terminal 5 te va diciendo dónde está Milo. Busca estos mensajes en este orden:

1. `llego a puerta` e `invitado_1 listo` con Alex. Milo va al sofá y después a la mesa del comedor por la taza.
2. `orden terminada para invitado_1`. Milo vuelve a la puerta. Deja la terminal 5 abierta para el segundo invitado.
3. `invitado_2 listo` con Sam. Milo vuelve al sofá, va a la mesa del comedor por el tazón y regresa para entregarlo.
4. `orden terminada para invitado_2` y **`LISTO: entregas confirmadas por el orquestador: 2/2.`** Genera el reporte del apartado 7. Si también quieres registrar las presentaciones y la bolsa, deja HRI abierto hasta ver `reto terminado` en la terminal 4.

Las pausas de unos cinco segundos entre frases son normales en esta prueba por texto. Si aparece `no llego a puerta`, `no llego a dining_table`, `entrega sin confirmar` o `PRUEBA INCOMPLETA`, guarda el reporte del apartado 7 antes de repetir. En RViz, comprueba que Milo se movió. En la terminal 1, avisos repetidos de `PARADO adelante` indican que el filtro de seguridad frenó al robot.

**Si estabas usando el punto anterior `indoor`**, recompila HRI con el bloque de compilación de la terminal 2, reinicia el orquestador con el bloque actualizado de la terminal 3 y comprueba que diga `yendo a puerta (puerta_sim)`. La meta de simulación queda alineada con la pose inicial de Gazebo. Si Milo ya quedó atravesado en la entrada en un intento anterior, reinicia la simulación desde el apartado 0 para recuperar la pose inicial antes de probar la nueva trayectoria.

### 6.3. Repetir sin cerrar Gazebo

1. Si la terminal 5 sigue esperando, pulsa **Ctrl+C** allí.
2. Si Milo sigue moviéndose, espera a que termine la meta anterior. En la terminal 3, pulsa **Ctrl+C** y pega otra vez el bloque del apartado 4. Espera `task_orchestrator_node listo`. Las terminales 1 y 2 se quedan abiertas.
3. Regresa a la terminal 5 y repite los apartados 6.1 y 6.2. Milo comienza desde su posición actual. Si la comprobación indica que Nav2 se apagó, usa la comprobación auxiliar del apartado 2.

## 7. Terminal 6 · Generar el reporte para compartir

Desde el PC, ejecuta este comando **mientras los contenedores siguen abiertos**. Sirve tanto si el pedido llegó a destino como si falló el arranque. Cambia la nota breve si quieres indicar algo que solo se vea en Gazebo, por ejemplo «RViz abrió, pero Milo no se movió».

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/reporte_milo.sh "Prueba del primer pedido"
```

Adjunta el archivo `.txt` que imprime el comando. Incluye revisión de Milo, dominios ROS, procesos activos, clientes y servidores de Nav2, reloj, último estado de la acción y las últimas líneas de los logs disponibles. Si no pudiste abrir los contenedores, el archivo igual recoge el estado de Docker y los logs que se hayan escrito. Los logs con nombre fijo corresponden a la última vez que ejecutaste cada bloque. Si repetiste solo una parte, indica cuál en la nota.

**Si salió bien**, el comando imprime `Adjunta este archivo al chat:` y una ruta que termina en `.txt`. Mensajes como `[salida=124]` dentro del reporte indican que una comprobación excedió su tiempo y sirven para el diagnóstico. Si no obtienes ninguna ruta, ejecuta `cd "$HOME/vision_hri_nav_ws" && mkdir -p reportes && bash scripts/reporte_milo.sh` desde el PC.

## 8. Apagar al terminar o volver a probar

Si quieres compartir el resultado, genera el reporte del apartado 7 mientras los contenedores siguen abiertos. Luego abre una terminal nueva y ejecuta el bloque del **apartado 0**. Ese mismo bloque sirve para apagar aunque una terminal esté bloqueada. Para repetir la prueba, vuelve al apartado 1.

## 9. Diagnóstico y recuperación

- **La acción no aparece.** Comprueba `docker exec milo printenv ROS_DOMAIN_ID` y `docker exec milo-hri-prueba printenv ROS_DOMAIN_ID`. Ambos deben devolver `73`. Revisa en la terminal 1 que Nav2 haya terminado de arrancar.
- **Hay dos servidores en `/navigate_to_pose`.** Detén el simulador de equipos y vuelve a lanzar el comando de la terminal 2 con `simular_navegacion:=false`. Repite `ros2 action info /navigate_to_pose` antes de iniciar.
- **Nav2 rechaza o aborta la meta.** Revisa AMCL y el marco `map` en RViz, el estado de `/bt_navigator` y el log de la terminal 1. Comprueba que el destino quede libre en el mapa. `dining_table` figura en ambos YAML de waypoints revisados.
- **No sale la orden.** Comprueba en la terminal 5 si aparece el texto enviado y guarda el reporte con el log del pedido. Si la secuencia ya venció, usa el apartado 6.3.
- **Qué guardar.** Captura de RViz, salida de `ros2 action info /navigate_to_pose` y logs con `yendo a dining_table` y `llego a dining_table`. Registra el resultado de Visión y Garra como simulado.

Con la imagen local `milo:humble` se comprobó la compilación de `hri_orchestrator` y que el simulador de equipos deja libre la acción de Nav2 con `simular_navegacion:=false`. Con Gazebo sin interfaz gráfica se comprobó que el YAML explícito carga los críticos de DWB y activa los nodos de navegación. El recorrido del pedido completo queda por confirmar en el escritorio.


### Si faltan paquetes de Milo o el launch falla antes de activar Nav2

Si el contenedor de simulación `milo` está abierto, revisa paquetes y recompila desde otra terminal del PC. Si quedó un launch a medias, detenlo con **Ctrl+C** primero.

```bash
cd "$HOME/robotics_lab/projects/robocup/milo_simulation/milo_ws"
set -o pipefail
docker exec milo bash -lc '
  source /opt/ros/humble/setup.bash
  cd /ros2_ws
  colcon build --symlink-install --packages-up-to andesrobot_bringup
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/compilacion-milo.log"
```

Si compila, vuelve a ejecutar la terminal 1. Si el contenedor no existe, la terminal 1 es la que lo crea. Si tu copia carece de la imagen, revisa la opción `./sim.sh imagen` del repositorio de Milo para construirla. Si falta `hri_orchestrator`, repite el bloque de compilación de la terminal 2 y reinicia sus dos nodos. Si alguna compilación falla, genera el reporte de la terminal 6 con el error presente.

### Si los contenedores existen pero no aparecen nodos

`milo` y `milo-hri-prueba` pueden seguir abiertos aunque los procesos que arrancaste con `docker exec` hayan terminado. Busca `gzserver`, `bt_navigator`, `task_orchestrator_node` y `simulador_equipos` en la sección de procesos del reporte. Vuelve a levantar la terminal correspondiente antes de enviar el pedido.


### Si aparece `Entity [andesrobot] already exists`

Hay un Gazebo anterior en ejecución. Abre una terminal nueva y sigue el **apartado 0**. Cuando indique «Prueba detenida», ejecuta una sola vez el bloque de la terminal 1 y espera `Successfully spawned entity`. La terminal 2 es para HRI.

Para conectar la cámara y los modelos de Visión, continúa con la [prueba integrada de Visión](Prueba_Vision_HRI_Navegacion_Milo.md).

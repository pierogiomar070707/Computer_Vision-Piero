# Entrega 3 · Parte 2 · Interacción por voz con Milo

La persona responde por un micrófono real, escucha a Milo por un parlante real y muestra el rostro y el objeto a la cámara. Vosk transcribe las respuestas en inglés y Piper reproduce la voz de Milo. Nav2 mueve al robot en Gazebo. La garra confirma el agarre y la entrega por software. El objeto permanece en manos del equipo durante la demostración.

Usa el micrófono, el parlante y la cámara conectados al PC. Vosk transcribe lo que dices en inglés y Piper reproduce las respuestas de Milo. El intérprete de esta prueba acepta frases de registro y pedidos de objetos en inglés. Visión usa las imágenes de la cámara, Nav2 mueve a Milo en Gazebo y el simulador de Garra confirma el agarre y la entrega.

## 0. Empezar de cero o recuperar una prueba que falló

Abre **una terminal nueva del PC** con **Ctrl+Alt+T**. Copia y pega este bloque completo, incluso si dejaste otras terminales ocupadas con Gazebo, HRI o un monitor de ROS:

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/detener_prueba_milo.sh
```

El bloque detiene los contenedores de esta prueba y con ellos salen Gazebo, RViz, Nav2, HRI y sus monitores. Tus archivos y reportes quedan guardados. Si concluye con «Prueba detenida», puedes cerrar las ventanas o pestañas de la prueba anterior. Luego sigue desde el apartado 1. Si indica que queda otro Gazebo o que no pudo identificar la simulación, resuelve primero el mensaje que imprime.

## 1. Preparación en el PC

Ejecuta todo desde una sesión de escritorio. La prueba utiliza Docker y la imagen local `milo:humble`. Usa el dominio ROS **73** en todas las terminales de esta guía y resérvalo para esta simulación. Sigue el orden de las terminales.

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
  docker cp "$HOME/vision_hri_nav_ws/config/giro_vision_milo.yaml" milo:/tmp/giro_vision_milo.yaml &&
  docker cp "$HOME/vision_hri_nav_ws/scripts/configurar_nav2_vision_milo.py" milo:/tmp/configurar_nav2_vision_milo.py &&
  docker cp "$HOME/vision_hri_nav_ws/scripts/milo_nav_vision.launch.py" milo:/tmp/milo_nav_vision.launch.py &&
  docker exec -it milo bash -lc '
  set -e
  source /opt/ros/humble/setup.bash
  source /ros2_ws/install/setup.bash
  python3 /tmp/configurar_nav2_vision_milo.py \
    /ros2_ws/src/andesrobot_navigation/config/nav2_params.yaml \
    /tmp/giro_vision_milo.yaml /tmp/milo-nav-vision.yaml
  exec ros2 launch /tmp/milo_nav_vision.launch.py
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/navegacion.log" | awk '
    { print; fflush() }
    /Successfully spawned entity/ { robot = 1 }
    /lifecycle_manager_navigation.*Managed nodes are active/ { nav = 1 }
    /lifecycle_manager_persona.*Managed nodes are active/ { persona = 1 }
    robot && nav && persona && !listo {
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

**Si salió bien**, la terminal imprime `LISTO: Milo fue creado y Nav2 está activo.` El bloque comprueba la creación del robot y la activación de Nav2 y del giro de personas. Deja esta terminal abierta. Si ves a Milo ubicado en RViz, abre la terminal 2. Milo espera una meta antes de moverse.

Pueden aparecer avisos transitorios de audio, lidar o transformaciones mientras Gazebo crea el robot. Si ves `LISTO` y la simulación se ve bien, continúa. Si los avisos se repiten o Milo no aparece en el mapa, usa la comprobación auxiliar.

**Si faltan paquetes**, ve a la compilación del apartado 11 de esta guía y vuelve a ejecutar solo esta terminal. **Si aparece `Entity [andesrobot] already exists`**, usa el reinicio del apartado 0 porque hay una simulación duplicada.

**Si el log dice `Robot is out of bounds of the costmap!`**, comprueba si la creación del robot quedó más arriba:

```bash
grep -E 'Successfully spawned entity|Setting pose|Managed nodes are active' \
  "$HOME/vision_hri_nav_ws/reportes/navegacion.log"
```

La posición anterior (`x=-7.2`) dejaba el lidar al borde del mapa. El bloque actualizado usa `x=-6.5` para la aparición y el bloque auxiliar usa la misma coordenada para AMCL. Si ya arrancaste con la pose anterior, pulsa **Ctrl+C** en la terminal 1 y vuelve a ejecutar solo su bloque actualizado una vez que el proceso `gzserver` haya salido. Puedes dejar HRI abierto. Si el proceso sigue activo, usa el apartado 0. Cambiar solo la pose de AMCL dejaría al robot en un lugar distinto en Gazebo.

### Ajustar la velocidad de los dos barridos

Edita [config/giro_vision_milo.yaml](config/giro_vision_milo.yaml). `max_rotational_vel` limita la velocidad al buscar objetos y `max_rotational_vel_persona` fija la máxima al buscar al destinatario después de llegar a la sala. `min_rotational_vel` fija la velocidad mínima y `rotational_acc_lim` controla la suavidad de la aceleración y la desaceleración. La terminal 1 aplica estos valores a `/spin` para objetos y `/spin_persona` para el destinatario. Nav2 usa los parámetros normales de desplazamiento y orientación para llegar a los waypoints. El límite de este archivo se aplica al barrido en el punto de búsqueda y en la sala. Guarda el archivo y reinicia la terminal 1 para aplicarlos. Si pruebas un giro por debajo de unos 0,13 rad/s, revisa también el límite de 50 segundos en `esperar_en_giro` de `src/hri/hri_orchestrator/hri_orchestrator/conectores.py`, porque una vuelta podría necesitar más tiempo.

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

## 3. Terminal 2 · Compilar HRI y arrancar Garra simulada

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

**Si salió bien**, `docker run` imprime un ID largo y la compilación termina con `Summary: 1 package finished`. **Si el nombre del contenedor ya está en uso**, comprueba si puedes reutilizarlo con `docker exec milo-hri-prueba printenv ROS_DOMAIN_ID`. Si devuelve `73`, omite el bloque de creación y ejecuta directamente el de compilación. Si el contenedor pertenece a esta prueba pero está detenido o tiene otro dominio, ejecuta `docker rm -f milo-hri-prueba` y vuelve a ejecutar solo los bloques de la terminal 2. Si la compilación falla, comparte el reporte del apartado 10 antes de tocar Gazebo.

Arranca Garra simulada en la terminal 2 y déjala abierta.

```bash
docker exec -it milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash && source /tmp/hri_ws/install/setup.bash &&
  exec ros2 run hri_orchestrator simulador_equipos --ros-args \
    -p simular_navegacion:=false -p simular_vision:=false
'
```

Debe aparecer `simulador de Garra listo`. Si tu nodo anuncia que simula Visión, repite la compilación del este apartado y vuelve a arrancarlo.

## 4. Arrancar Visión

### Elegir si quieres ver la interfaz

**Con la ventana de Visión**, pega desde el escritorio:

```bash
cd "$HOME/vision_hri_nav_ws"
MILO_PREVIEW=true bash scripts/iniciar_vision_milo.sh
```

**Sin la ventana de Visión**, pega:

```bash
cd "$HOME/vision_hri_nav_ws"
MILO_PREVIEW=false bash scripts/iniciar_vision_milo.sh
```

La ventana **Milo · Visión** reúne tres paneles. Los tres paneles permanecen centrados y los videos conservan su proporción incluso al redimensionar. Cámara en vivo confirma que llegan imágenes. Detección de objetos muestra el video anotado durante una búsqueda. El panel facial muestra si Milo está registrando a un invitado o verificando su identidad para entregar. Cuando HRI obtiene su nombre y confirma el registro, el panel muestra el ID y el nombre asignado, por ejemplo `Registro completado · invitado_1 · Alex`. El texto amarillo dentro de la imagen indica `Registro` o `Entrega`, con el nombre y el ID. El panel facial conserva el último fotograma confirmado hasta la siguiente solicitud. Entre solicitudes se pausa la inferencia facial y la cámara en vivo sigue disponible.

**Espera** a que termine la compilación y aparezcan `A listo` y `B listo`. Esta terminal mantiene abiertos el registro facial, el detector y el puente HRI. Si falla, revisa `reportes/vision.log`.

## 5. Elegir una fuente de imágenes (obligatorio)

Para usar una webcam conectada como `/dev/video0` antes del arranque, pega en otra terminal del PC:

```bash
docker exec -it milo-vision-prueba bash -lc '
  source /opt/ros/humble/setup.bash && source /tmp/install/setup.bash &&
  exec ros2 run robocup_vision camera_node
'
```

Para una prueba reproducible, también puedes reproducir un rosbag que contenga `/camera/image_raw`. En una terminal del PC, sustituye la ruta por tu carpeta de grabación. Usa una única fuente por prueba.

```bash
docker run --rm --network host --ipc host -e ROS_DOMAIN_ID=73 \
  -v "/ruta/al/rosbag:/bag:ro" --entrypoint bash milo:humble -lc \
  'source /opt/ros/humble/setup.bash && ros2 bag play /bag --loop --topics /camera/image_raw'
```

Si tu modelo de Gazebo ya publica la cámara del robot, usa el tópico que aparezca en `ros2 topic list -t`. Arranca Visión con el tópico de ejemplo sustituido por el tuyo y activa el reloj de simulación:

```bash
MILO_CAMERA_TOPIC=/gripper_camera/color/image_raw MILO_CAMERA_SIM_TIME=true \
  bash "$HOME/vision_hri_nav_ws/scripts/iniciar_vision_milo.sh"
```

Para verificar esa fuente, usa el mismo tópico en el siguiente comando.

Desde otra terminal verifica que llegan imágenes y consulta las clases del modelo:

```bash
docker exec milo-vision-prueba bash -lc '
  source /opt/ros/humble/setup.bash &&
  timeout 10 ros2 topic echo /camera/image_raw --once --field width --qos-reliability best_effort &&
  timeout 15 ros2 service call /vision/list_classes std_srvs/srv/Trigger "{}"
'
```

Continúa cuando aparezcan un ancho positivo y la clase `spoon`. Si vence la espera, comprueba la fuente y el dominio 73.

## 6. Arrancar el orquestador

Desde una terminal nueva del PC, arranca el orquestador:

```bash
docker exec -it milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash && source /tmp/hri_ws/install/setup.bash &&
  exec ros2 run hri_orchestrator task_orchestrator_node --ros-args \
    -p use_sim_time:=true -p esperar_timbre:=false -p intentos:=1 \
    -p waypoint_puerta:=puerta_sim -p solo_primer_invitado:=true \
    -p barrido_vision:=true -p accion_giro_persona:=/spin_persona
' 2>&1 | tee "$HOME/vision_hri_nav_ws/reportes/orquestador.log"
```

Espera el mensaje `task_orchestrator_node listo` y deja esta terminal abierta. Prepara el audio antes de iniciar el reto en el apartado 9.

## 7. Conectar el audio y arrancar la voz

Conecta el micrófono y el parlante al PC. Milo usa automáticamente la **Entrada** y la **Salida** predeterminadas de Ubuntu. Si tienes varios dispositivos y Ubuntu eligió otro, cámbialo en **Configuración → Sonido**. Ahí puedes comprobar que el medidor de entrada se mueve al hablar.

Reutiliza la terminal que usaste para comprobar la cámara en el paso 5. Esa será tu **terminal de control** hasta el final de la prueba. Pega:

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/iniciar_voz_milo.sh --fondo
```

La primera ejecución puede tardar mientras prepara la imagen y el modelo de voz. Cuando aparezca `LISTO: voz de Milo activa.`, continúa en la misma terminal. Si repites el comando con la voz activa, comprueba la instancia que ya está funcionando.

## 8. Escuchar el saludo de prueba (opcional)

Pausa cualquier música o video del PC para que la medición corresponda a Milo. En la terminal de control pega este bloque. Cuando termine, vuelve a pegarlo para comprobar el segundo saludo.

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/probar_saludo_milo.sh
```

Continúa al paso 9 cuando escuches «Hello, I am Milo» en ambas pruebas. Si aparece `SEÑAL DETECTADA` pero escuchas silencio, abre **Configuración → Sonido → Salida**, selecciona el parlante y pulsa **Probar**. Repite este bloque cuando escuches la prueba de Ubuntu. Si aparece `SIN SEÑAL`, comparte `reportes/saludo.log` junto con el reporte del paso 10.

## 9. Hacer la entrega por voz

Usa la **terminal de control**. Mantén abiertas las terminales de los pasos anteriores. Al mostrar `reto terminado`, Milo se queda quieto en la última posición y el orquestador espera una nueva orden. Para empezar o repetir, elige **uno** de estos dos bloques. Puedes cambiar la cantidad de invitados entre retos desde la misma terminal, sin recompilar ni reiniciar los nodos.

**Una persona.** Milo vuelve a la puerta, atiende a un invitado y termina después de la entrega.

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/iniciar_reto_voz_milo.sh 1
```

**Dos personas.** Milo atiende al primer invitado, vuelve por el segundo y continúa con las presentaciones y la bolsa.

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/iniciar_reto_voz_milo.sh 2
```

Cada bloque comprueba la ruta desde la posición actual, solicita una sola ronda con la cantidad de invitados elegida y espera la respuesta del orquestador. Cuando veas `CONFIRMADO: el orquestador aceptó la ronda`, la solicitud ya fue aceptada. Si ves `PENDIENTE` después de actualizar, recompila HRI (paso 3) y reinicia el orquestador (paso 6). Espera `inicio del reto` y `yendo a puerta (puerta_sim)` en la terminal del orquestador. Aunque la terminal de control ya muestre el prompt, espera a ver `reto terminado` antes de iniciar otra ronda. Si cerraste el orquestador con Ctrl+C, arranca primero el paso 6. Si ya cerraste toda la simulación, comienza por el paso 0.

1. Cuando Milo llegue a la puerta y pida nombre y bebida, espera a que termine de hablar. Di **“My name is Alex and my favorite drink is water.”**
2. Cuando escuches “Please look at the camera so I can register your face”, mira a la cámara y mantén tu rostro centrado hasta que Milo confirme el registro. En el visor, el registro confirmado debe mostrar su nombre en el panel facial.
3. Cuando Milo llegue al sofá y pregunte qué quieres, espera a que termine de hablar. Di **“Bring me the spoon from the dining table.”** Si escuchas “Could you repeat your order, please?”, espera a que Milo termine la frase y repite el pedido completo. Milo abrirá otro turno de escucha cada vez que lo necesite.
4. Cuando llegue a la mesa y pida la cuchara, muéstrala a la cámara. Retírala después de que Garra simulada confirme el agarre.
5. Cuando Milo regrese a la sala y busque al destinatario, centra otra vez el rostro de Alex. El resultado esperado es `orden terminada para invitado_1`.

Si elegiste dos invitados, espera a que Milo vuelva a la puerta. La segunda persona puede decir **“My name is Sam and my favorite drink is tea”** y pedir **“Bring me the bowl from the dining table.”** Usa un rostro distinto durante su registro y confirmación. Muestra una bolsa cuando Milo la pida después de las dos entregas. El final de esta ronda es `bolsa recibida` seguido de `reto terminado`.

**Repetir después de una entrega.** Cuando aparezca `reto terminado` en el orquestador, vuelve a la misma terminal de control. Pulsa ↑ y Enter para repetir el último comando, o ejecuta `bash scripts/iniciar_reto_voz_milo.sh 2` para pasar de uno a dos invitados. También puedes volver a `1` en la siguiente ronda. Milo parte desde donde quedó, regresa a la puerta y registra de nuevo a los invitados. Mantén activos la cámara, Visión, voz, Gazebo, Garra y el orquestador durante todas las rondas.

**Pedido alternativo con Red Bull.** Cuando Milo pida la orden, di **“Bring me the Red Bull from the dining table.”** Muestra la lata a la cámara cuando Milo llegue a la mesa. Si omites el lugar, Milo irá al refrigerador. El orquestador debe registrar `redbull` como clase del objeto.

Si ya tenías HRI y voz abiertos al actualizar el catálogo, recompila con el bloque del paso 3 y vuelve a arrancar Garra simulada y el orquestador. Reinicia también el contenedor de voz como indica el paso 10 para que el intérprete cargue el catálogo nuevo.

## 10. Diagnóstico y entrega a Garra

- Si Milo no responde a tu frase, revisa **Configuración → Sonido → Entrada** y comprueba que se mueve el medidor al hablar. En la terminal de control, `docker logs --tail 50 milo-voz-prueba` muestra lo que escuchó Milo.
- Si entiendes el saludo pero falla el pedido, mira la frase reconocida en `/hri/speech_text`. El intérprete usa el catálogo de `src/hri/hri_orchestrator/config/nombres.yaml`. Para el primer ensayo usa las frases indicadas.
- Si cambiaste de dispositivo y necesitas reiniciar la voz, guarda primero el reporte de abajo. En la terminal de control ejecuta `docker rm -f milo-voz-prueba` y repite el comando del paso 7. Gazebo y Visión pueden seguir abiertos.
- Cuando el equipo de Garra conecte su implementación, los comandos y las confirmaciones que debe reproducir están en `src/hri/hri_orchestrator/config/topicos.yaml`, bajo `garra`.

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/reporte_milo.sh "Prueba con voz y Visión"
```

Guarda el TXT indicado antes de cerrar. Desde una terminal del PC ejecuta:

```bash
cd "$HOME/vision_hri_nav_ws"
bash scripts/detener_prueba_milo.sh
```

## 11. Recuperar la compilación de Milo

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

Si compila, vuelve a ejecutar la terminal 1. Si el contenedor no existe, la terminal 1 es la que lo crea. Si tu copia carece de la imagen, revisa la opción `./sim.sh imagen` del repositorio de Milo para construirla. Si falta `hri_orchestrator`, repite el bloque de compilación de la terminal 2 y reinicia Garra y el orquestador. Si alguna compilación falla, genera el reporte del apartado 10 con el error presente.

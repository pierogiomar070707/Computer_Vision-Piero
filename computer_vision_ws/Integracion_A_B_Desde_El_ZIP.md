> Desde GitHub, instala con [Lyrical](docs/instalacion_lyrical.md) o [Humble](docs/instalacion_humble.md). Los pasos de extracción ZIP siguientes corresponden al formato de entrega anterior. Para el flujo actual usa [prueba A+B](docs/prueba_a_b.md).

# Integración A→B desde el ZIP · Una cámara y un orquestador

La actualización de Milo incorpora reconocimiento por nombre, búsqueda continua de objetos y una cola de pedidos por invitado. La demo común es `vision_ab_demo`. Usa los nodos reales de A (`person_registry`) y B (`object_search`) mediante sus contratos ROS existentes. No ejecuta HRI por voz, Navegación ni Garra: el nombre, el pedido y la confirmación de llegada se introducen a mano.

**Si ya tienes A y B instalados y todas las terminales cerradas:** comienza en el **paso 2** para compilar el nuevo ejecutable una vez; después abre las terminales del **paso 3**. En sesiones posteriores puedes comenzar directamente en el paso 3. No ejecutes el notebook `.ipynb` ni vuelvas a extraer el ZIP sobre un workspace en uso.

## 1. Primera instalación en otro equipo

Necesitas Ubuntu con ROS instalado (Humble en el robot; Lyrical en el equipo de desarrollo), webcam, este ZIP y conexión para las dependencias de Python. El ZIP incluye el peso YOLO y los dos ONNX faciales. No incluye entornos, compilaciones ni registros reales de personas.

Si no existe `$HOME/computer_vision_ws`, extrae el ZIP recibido:

```bash
unzip -t "$HOME/RoboCup_Vision_AB_A_v0.7.zip" &&
unzip -n "$HOME/RoboCup_Vision_AB_A_v0.7.zip" -d "$HOME"
```

Si ya existe esa carpeta, conserva la copia que estás usando o renómbrala antes de extraer; no mezcles versiones. Sigue el **paso 1** de [Modulo_B_Desde_El_ZIP.md](Modulo_B_Desde_El_ZIP.md) para instalar paquetes Ubuntu/ROS, eligiendo Humble o Lyrical. Es una operación de instalación, no necesitas abrir sus demos individuales.

Crea el entorno en un workspace nuevo:

```bash
cd "$HOME/computer_vision_ws" &&
/usr/bin/python3 -m venv --system-site-packages .venv_ros &&
touch .venv_ros/COLCON_IGNORE &&
source .venv_ros/bin/activate
```

Instala las dependencias de **ambos módulos**. Copia solo el bloque de tu distribución.

**Humble · Ubuntu 22.04:**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements.txt \
  -r src/robocup_vision/requirements-face.txt \
  'numpy<2' 'opencv-python==4.11.0.86'
```

**Lyrical · Ubuntu 26.04:**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements.txt \
  -r src/robocup_vision/requirements-face.txt
```

No instales variantes adicionales de OpenCV en el mismo entorno. Si A y B ya funcionan, conserva su entorno. Verifica los modelos de A:

```bash
cd "$HOME/computer_vision_ws" &&
python3 scripts/descargar_modelos_a.py --check &&
test -s src/robocup_vision/models/best.pt
```

Si falta un ONNX, ejecuta `python3 scripts/descargar_modelos_a.py` y repite la comprobación. Ver [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md): instrucciones Humble preparadas; validación en ese equipo pendiente.

## 2. Compilar después de actualizar el workspace

La compilación instala los ejecutables de la demo y del puente HRI. Copia solo el bloque correspondiente.

**Humble:**

```bash
cd "$HOME/computer_vision_ws" &&
source /opt/ros/humble/setup.bash &&
source .venv_ros/bin/activate &&
python -m colcon build --symlink-install --packages-select robocup_vision &&
source install/setup.bash &&
ros2 pkg executables robocup_vision
```

**Lyrical:**

```bash
cd "$HOME/computer_vision_ws" &&
source /opt/ros/lyrical/setup.bash &&
source .venv_ros/bin/activate &&
python -m colcon build --symlink-install --packages-select robocup_vision &&
source install/setup.bash &&
ros2 pkg executables robocup_vision
```

Confirma que aparecen `hri_vision_bridge`, `vision_ab_demo`, `person_registry`, `object_search` y `camera_node`. Después deja abierta o cierra esta terminal: los bloques siguientes cargan su propio entorno.

## 3. Arranque desde todas las terminales cerradas

Abre una terminal por cada bloque y déjala abierta. **No arranques `person_demo`, `search_demo`, `yolo_node` ni `vision.launch.py` para esta prueba.** Los dos primeros se sustituyen por el orquestador común; `yolo_node` es otro detector continuo y publica en el mismo tópico anotado de B. Cierra las aplicaciones que estén usando la webcam.

Cada bloque usa `source scripts/entorno_vision.bash`, que detecta la distribución si solo hay una instalada. Si hay varias, sustituye esa línea **en cada terminal** por `source scripts/entorno_vision.bash lyrical` en este PC o `source scripts/entorno_vision.bash humble` en Milo. Ninguna variable del paso de compilación se conserva automáticamente en terminales nuevas. Todos los nodos de esta prueba deben usar el mismo dominio ROS; si exportas `ROS_DOMAIN_ID=12` para integrar HRI, debes hacerlo en todas las terminales.

**Terminal 1 · Único orquestador de prueba A→B**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision vision_ab_demo --ros-args \
  -p registration_timeout:=60.0 \
  -p recognition_timeout:=90.0 \
  -p search_timeout:=0.0 \
  -p recipient_timeout:=90.0 \
  -p observation_timeout:=2.0
```

Estos son los plazos por defecto que la demo enviará explícitamente a A/B. Se pueden sustituir por `--timeout` en cada comando. Solo B admite `0` para buscar sin límite. La demo empieza sin persona ni misión activa; no recupera su estado al reiniciar.

**Terminal 2 · Único publicador de cámara frontal**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision camera_node --ros-args -p camera_index:=0
```

Para `/dev/video2` usa `camera_index:=2`. Si ya existe un publicador válido de `/camera/image_raw`, úsalo y omite este bloque. No abras la misma webcam desde A/B ni desde otra aplicación.

**Terminal 3 · A esperando pedidos de registro/reconocimiento**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision person_registry --ros-args \
  -p input_topic:=/camera/image_raw \
  -p "model_dir:=$PWD/src/robocup_vision/models" \
  -p "data_dir:=$HOME/.local/share/robocup_vision/prueba_ab_01" \
  -p face_detection_confidence:=0.80 \
  -p recognition_threshold:=0.45 \
  -p recognition_margin:=0.05 \
  -p location_iou:=0.20 \
  -p location_max_gap:=1.0 \
  -p registration_samples:=5 \
  -p registration_consistency:=0.45 \
  -p sample_interval:=0.3 \
  -p confirmation_frames:=3 \
  -p request_timeout:=30.0 \
  -p camera_timeout:=5.0
```

`prueba_ab_01` es una carpeta nueva de prueba; los registros de la guía individual podían estar en `prueba_a_01`. Para recuperarlos debes indicar ese mismo `data_dir`. Repetir el registro de un ID existente actualiza su único registro al completar. Cambia de carpeta si los mismos IDs ahora corresponden a otras personas. La demo envía su plazo de 60/90 s, con prioridad sobre los 30 s generales de A.

**Terminal 4 · B esperando clases del orquestador**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision object_search --ros-args \
  -p "model_path:=$PWD/src/robocup_vision/models/best.pt" \
  -p input_topic:=/camera/image_raw \
  -p confidence:=0.45 \
  -p confirmation_frames:=3 \
  -p confirmation_iou:=0.30 \
  -p max_confirmation_gap:=1.0 \
  -p request_timeout:=0.0 \
  -p camera_timeout:=5.0
```

Los umbrales y confirmaciones se cambian en estos bloques y requieren reiniciar el nodo correspondiente. Los plazos por pedido se pueden elegir sin reiniciar. Consulta las guías individuales para el significado de cada parámetro.

**Terminal 5 · Visor (opcional)**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
QT_QPA_PLATFORM=xcb ros2 run rqt_image_view rqt_image_view
```

`QT_QPA_PLATFORM=xcb` abre el visor con X11, mediante XWayland si tu escritorio usa Wayland. Afecta solo a este comando y evita el aviso de captura del ratón de Wayland. Si cierras con Ctrl+C, puede aparecer un aviso de `class_loader` durante el cierre.

Selecciona `/camera/image_raw` antes de empezar, `/vision/person/image_annotated` durante A y `/detections/image_annotated` durante B. Cada imagen anotada deja de actualizar al terminar su operación; la original continúa. No son dos cámaras diferentes.

**Terminal 6 · Monitor del resumen persona→objeto**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 topic echo /demo/vision_ab/result --full-length
```

Abrir antes de la búsqueda: este tópico es volátil. Muestra los resultados terminales de B asociados a la persona, tanto éxitos como fallos, cancelaciones o plazos vencidos. No es una orden a Garra ni una confirmación de entrega.

## 4. Secuencia principal: registrar, confirmar llegada y buscar

Todos estos comandos se escriben **en la terminal 1 dentro de `vision_ab_demo`**, no en un Bash nuevo.

1. **Registro de la persona.** Elige solo una alternativa:

```text
registrar_id invitado_1 Piero --timeout 60
```

O bien el mismo registro con ID generado automáticamente:

```text
registrar Piero --timeout 60
```

También se admite `registrar_id invitado_1 --timeout 60` si HRI aún no conoce el nombre. Muestra un solo rostro claro a la cámara. Espera **Registro confirmado** y el estado `waiting_room`. La demo conserva el `person_id` que se usará para asociar el pedido; `request_id` es otro identificador y cambia en cada operación. Si el registro falla o vence el plazo, no habilita la llegada ni una misión nueva.

2. **Simular la llegada a la sala.** Cuando quieras confirmar esa etapa manual:

```text
llegada
```

Se imprime **Llegada a sala CONFIRMADA A MANO** y pasa a `ready_search`. No se ha movido el robot: en la integración real este evento vendrá de Navegación. La colocación en la zona probable de búsqueda también es manual en esta demo; coloca la cámara antes de pedir el objeto.

3. **Pedido y búsqueda del objeto:**

```text
buscar spoon --timeout 60
```

Aquí `buscar` es obligatorio: la demo común necesita una orden explícita. B recibe clase y un ID nuevo. La asociación con `invitado_1` queda en el orquestador, no en el modelo YOLO. Muestra la cuchara o gira la cámara a mano; observa el video anotado B. Las otras clases del peso son `bottle`, `bowl`, `redbull`, `card`, `bag`, `pringles`, `rubik` y `fork`.

4. **Resultado confirmado:** tras las confirmaciones de B, la terminal muestra **VISIÓN COMPLETADA**, con persona y objeto, y la etapa pasa a `completed`. El monitor recibe el resumen. Esto demuestra el recorrido de Visión; no demuestra giro autónomo, aproximación, agarre ni entrega. El resumen lo indica como `not_executed`.

Puedes pedir otro objeto para la misma persona con `buscar bottle --timeout 60`; conserva persona y llegada, pero genera otro ID de búsqueda. Para una persona o misión nueva, vuelve a registrar; solo después de `registered` se reinicia la etapa de llegada. Un re-registro fallido conserva el contexto anterior y los registros visuales según el contrato A.

### Después del objeto: localizar al destinatario original

Desde AB-v0.7 puedes continuar, después del `found` de B, escribiendo cada comando por separado en la terminal 1:

```text
agarrado
```

Confirma **a mano** el agarre; no activa la garra. Después:

```text
regreso_sala
```

Confirma **a mano** el regreso de Navegación. Luego:

```text
localizar_destinatario --timeout 90
```

A busca el ID original entre varios rostros y mantiene inferencia. Al confirmar un único candidato, la demo emite `stop_requested` (solo diagnóstico de simulación). Con el objetivo visible y reciente puedes escribir:

```text
detenido
```

Confirma **a mano** la parada, sin demostrar distancia adecuada ni entrega. La inferencia continúa; si el objetivo se pierde o la observación vence, deja de ser válida esa confirmación visual. `cancelar` o el plazo terminan la localización y permiten repetirla. No hay órdenes reales de movimiento, agarre o entrega. Procedimiento, campos visuales y prueba de varias personas en [Localizacion_Destinatario.md](Localizacion_Destinatario.md).

## 5. Controles experimentales y recuperación

En la terminal del orquestador, usa **← / →** para mover el cursor y corregir el comando antes de pulsar Enter. Usa **↑ / ↓** para recorrer los comandos de esta sesión.

| Comando de la terminal 1 | Efecto |
|---|---|
| `agarrado` | Tras `found` de B, confirma manualmente el agarre para continuar. |
| `regreso_sala` | Después de `agarrado`, confirma manualmente el regreso. |
| `localizar_destinatario --timeout 90` | Localiza al ID original entre varios rostros, de forma continua. |
| `detenido` | Confirma parada manual solo con objetivo confirmado reciente en localización activa. |
| `estado` | Muestra etapa, misión, persona y pedido activo. |
| `ayuda` | Muestra comandos de la demo común. |
| `buscar spoon --timeout 0` | Busca sin límite, hasta encontrar, cancelar o fallar. |
| `cancelar` | Cancela A o B activo, sin liberar el pedido local hasta recibir respuesta terminal. |
| `barrido_fin` | Solo con B activo: simula fin de giro y solicita cancelación por el ID activo. |
| `reconocer actual --timeout 90` | Reconoce puntualmente a la persona de esta misión. |
| `reconocer actual --continuo --timeout 90` | Mantiene inferencia facial durante el plazo; coincidencias no avanzan la misión. |

Se puede sustituir `actual` por `ultimo` o el ID de la persona seleccionada; no se permite reconocer otro ID y asociarlo silenciosamente a esta misión. `reconocer` sin argumentos utiliza a la persona actual. El comando `reconocer actual` requiere un registro de esta sesión. Para buscar por nombre puedes utilizar los registros persistentes del `data_dir` de A.

Durante reconocimiento continuo no se aceptan otros pedidos hasta finalizar o cancelar. Al terminar vuelve a la etapa anterior; `completed` de A continuo no significa misión, persona o entrega confirmadas. Un reconocimiento puntual exitoso también vuelve a la etapa anterior, sin activar automáticamente búsqueda o agarre.

**Fallos de B:** `timeout`, `cancelled`, `error` o `rejected` vuelven a `ready_search` conservando persona y llegada. Permiten otro `buscar`. Un error de cámara no significa objeto ausente. Si otro cliente dejó B ocupado, cerrar esta demo no cancela la búsqueda de ese otro cliente; por eso no deben convivir las demos individuales con la común.

**Cancelar y esperar:** después de `cancelar` o `barrido_fin`, espera el resultado antes de mandar otro pedido. Puede ganar un `found` que B ya procesó antes de cancelar: ese resultado completa la parte visual y un rechazo tardío del cancel no lo deshace. `barrido_fin` no convierte automáticamente el resultado en «objeto ausente» ni demuestra un giro físico.

**Si se pierde un nodo o la comunicación:** la demo no tiene recuperación distribuida automática. El plazo se ejecuta en A/B; si un nodo se cierra, no puede confirmar cancelación. No asumir que el pedido remoto terminó por cerrar esta terminal. Para un cierre normal escribe `cancelar`, espera la respuesta y después usa Ctrl+C. Si cierras la demo con una operación activa, intenta cancelar si el contexto ROS sigue disponible, sin esperar confirmación, y lo advierte: comprueba A/B o reinícialos antes de comenzar otra sesión.

### Experimentar con el reconocimiento por nombre

En la terminal de `vision_ab_demo`, registra primero a la persona con el nombre que quieras buscar. Por ejemplo, escribe `registrar_id invitado_1 Piero` y espera **Registro confirmado**. Luego puedes ejecutar:

```text
reconocer Piero --continuo --timeout 60
```

Para un nombre con espacios, registra el nombre completo, por ejemplo con `registrar_id invitado_2 Piero Ivan`. Tras confirmar el registro:

```text
reconocer Piero Ivan --continuo --timeout 60
```

`Piero Ivan` se interpreta como **un solo nombre completo**. El Módulo A busca el nombre registrado, sin distinguir mayúsculas y minúsculas, en el directorio de registros con el que arrancó. Si vuelves a registrar el mismo ID con otro nombre, usa el nuevo nombre en el siguiente pedido. Si el nombre no existe o coincide con más de un ID, A devuelve un rechazo.

El orquestador muestra observaciones `recognized` cuando confirma la coincidencia. La prueba sigue durante 60 segundos y termina con `completed` si la cámara sigue entregando imágenes. Escribe `cancelar` para terminar antes. Esta prueba deja al orquestador en la etapa de misión desde la que la ejecutaste.

### Experimentar con varias personas en un solo pedido

Registra a cada persona con su propio ID. En la terminal del orquestador, separa los nombres con comas:

```text
reconocer Aleja, Ivan --continuo --timeout 60
reconocer Aleja, Ivan, Piero Ivan --continuo --timeout 60
```

Ejecuta un ejemplo a la vez y usa los nombres de tus registros. Cada coma separa personas y `Piero Ivan` cuenta como un nombre completo. Durante el plazo puedes mostrarlas por turnos o juntas. El visor en `/vision/person/image_annotated` etiqueta cada rostro confirmado y el orquestador muestra su nombre e ID. Escribe `cancelar` para terminar antes. El pedido se rechaza si falta un nombre, si un nombre es ambiguo o si se pide dos veces la misma persona.

### Experimentar con la posición de la cámara y la confianza de YOLO

Con la cámara y el Módulo B activos, escribe en `vision_ab_demo`:

```text
buscar spoon --continuo --timeout 60 --confidence 0.35
```

```text
buscar redbull --continuo --timeout 60 --confidence 0.25
```

```text
buscar bag --continuo --timeout 60 --confidence 0.25
```

```text
buscar fork --continuo --timeout 60 --confidence 0.25
```


Cambia `spoon` por cualquier clase del modelo. En `rqt_image_view`, selecciona `/detections/image_annotated` y cambia el ángulo o distancia de la cámara. El orquestador imprime `observation` con `detected` cuando se confirma la detección y `not_detected` cuando deja de verse. Al finalizar el plazo imprime `completed`. Puedes usar `cancelar` antes. `--confidence` acepta valores entre 0 y 1 y aplica solo a ese pedido. Si lo omites, se usa el valor de arranque de B.

### Emular el pedido de HRI para una persona

Ejecuta estas líneas de una en una. Espera **Registro confirmado** antes de escribir `llegada`:

```text
registrar_id invitado_1 Piero
llegada
buscar spoon --timeout 60
```

La demo vincula este pedido con `invitado_1`, la persona activa de esa misión. Al recibir `found`, publica el ID, el nombre y el objeto en `/demo/vision_ab/result`. Para el siguiente invitado inicia otra misión con su propio ID. En el robot, HRI entrega el ID de la persona y el objeto solicitado al orquestador real. El orquestador conserva esa relación y envía a B la clase y el `request_id`.

Usa `--continuo` para una prueba de cámara independiente. Puede ejecutarse antes de registrar a alguien y conserva la etapa y el pedido de misión que ya existían.

### Emular dos pedidos asociados a distintos invitados

Con la cámara, A, B y la demo activos, escribe estos comandos de uno en uno. Espera **Registro confirmado** después de cada registro:

```text
registrar_id invitado_1 Piero
registrar_id invitado_2 Ivan
pedido invitado_1 bottle
pedido invitado_2 redbull
llegada
siguiente
```

`pedido` emula la entrada de HRI y guarda el ID del invitado con la clase. `llegada` habilita la búsqueda. `siguiente` inicia el primer pedido de la cola. Con `estado` puedes ver los invitados, la cola y el pedido activo. Cambia las clases según los objetos que tengas a mano.

Después de recibir `found` para la botella, confirma cada etapa manualmente:

```text
agarrado
regreso_sala
localizar_destinatario --timeout 90
```

Muestra a Piero y espera la observación `recognized` y la solicitud de parada. Escribe `detenido` y luego `entregado` para emular que la entrega se completó. Espera la confirmación de cierre y escribe `siguiente` para buscar el Red Bull de Ivan. La demo conserva el ID del pedido activo durante el recorrido. Si B cancela o agota el plazo, puedes volver a intentar con `siguiente` o retirar el primer pedido con `descartar`.

**Si HRI toma pedidos después de la llegada**, reinicia la demo con este bloque:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision vision_ab_demo --ros-args -p allow_orders_before_arrival:=false
```

Con esa opción, escribe `llegada` antes de los comandos `pedido`. El valor predeterminado es `true`, que deja anotar pedidos antes o después de llegar. En ambos modos B empieza después de `llegada` y `siguiente`.

## 6. Monitores y gráfico ROS

Puedes abrir cada monitor en una terminal adicional cargando el mismo entorno. Para ver el último estado de la demo aunque ya se publicó:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 topic echo /demo/vision_ab/state --qos-durability transient_local --full-length
```

Los resultados originales siguen disponibles en `/vision/person_result` y `/vision/search_result`. El resumen de `/demo/vision_ab/result` es diagnóstico de esta demo; un orquestador real se conecta directamente con A/B, sin depender de este tópico.

Gráfico opcional:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run rqt_graph rqt_graph
```

En **Nodes/Topics (all)** observa `vision_ab_demo` conectado con A y B, y **un único publicador** `/robocup_camera` en `/camera/image_raw`. Durante registro se conecta A a imágenes; durante búsqueda se conecta B. Para comprobar número de publicadores puedes usar `ros2 topic info /camera/image_raw`; debe mostrar uno. La demo no publica `/nav/...`, `/garra/...` ni órdenes de motores.

## 7. Prueba física para autorizar la siguiente etapa

1. Registra a una persona y comprueba que no puedes buscar antes de `registered` y `llegada`.
2. Confirma llegada a mano, pide un objeto y verifica que la terminal 6 asocia **el ID correcto de la persona con la clase correcta** y `found`.
3. Comprueba que `/camera/image_raw` sigue vivo antes, durante y después de A/B, con un solo publicador.
4. Busca sin objeto con `--timeout 0`, escribe `barrido_fin` y comprueba `cancelled`. Pide otro objeto sin reiniciar.
5. Busca sin objeto con `--timeout 5`: debe volver a `ready_search` tras `timeout`, conservando la persona. Muestra después el objeto en otro pedido y verifica éxito.
6. Después de un nuevo `found`, continúa con `agarrado`, `regreso_sala`, `localizar_destinatario --timeout 90` y `detenido`. Comprueba pérdida/recuperación del destinatario como indica Localizacion_Destinatario.md.
7. Prueba opcionalmente `reconocer actual --continuo --timeout 30`, cancelación y retorno a la etapa anterior. No debe disparar B ni declarar entrega.

Informa qué pasos pasaron y el primer mensaje de error si alguno falla. Este es el punto de comprobación antes de conectar HRI real. No hace falta implementar movimiento ni métricas nuevas para demostrar esta primera integración visual.

## 8. Continuar con el orquestador real o entregar a otra persona/IA

En el robot habrá **un único orquestador central**, que sustituye a `vision_ab_demo`. B conserva su contrato; A añade `action=locate` sin cambiar el significado de sus acciones anteriores. HRI aporta nombre/pedido; el orquestador mantiene los IDs; Navegación aporta llegada, fin de barrido, parada y aproximación. Garra/C aporta agarre. Ninguna de esas confirmaciones debe sustituirse silenciosamente por una detección visual.


Para conectar los tópicos de HRI con A y B, sigue [Integracion_HRI_Vision.md](Integracion_HRI_Vision.md).

La demo conserva invitados y pedidos en memoria durante la sesión. No guarda un historial permanente de misiones. La identidad de A sí persiste en su `data_dir`, que no se distribuye en el ZIP.

Pruebas automáticas:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ROS_DOMAIN_ID=89 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
python -m unittest discover -s src/robocup_vision/test -v
```

Usan estados, imágenes y detecciones sintéticos. Las pruebas de transporte ejecutan nodos A/B reales con motores falsos y un publicador compartido en un mismo proceso. No validan cámara real, red entre PCs ni Humble.

> Desde GitHub, instala con [Lyrical](docs/instalacion_lyrical.md) o [Humble](docs/instalacion_humble.md). Los pasos de extracción ZIP siguientes corresponden al formato de entrega anterior. Para el flujo actual usa [prueba A+B](docs/prueba_a_b.md).

# Módulo B desde cero · Del ZIP al gráfico de ROS

**Versión AB-v0.5:** B incluye confirmación temporal, cancelación y plazo opcional. Si ya tienes el workspace instalado, reinicia `search_demo` y `object_search` y sigue los pasos 5–8; no extraigas el ZIP sobre tu carpeta en uso. Con `--symlink-install` los cambios Python no requieren recompilar.

Al terminar tendrás la cámara frontal publicando desde una terminal, el Módulo B esperando pedidos en otra y el orquestador de prueba en una tercera. Podrás escribir una clase, mostrar el objeto, comprobar el resultado por ROS y ver las conexiones en `rqt_graph`.

Necesitas Ubuntu con ROS 2 instalado, una webcam, Internet para las dependencias y `RoboCup_Vision_AB_A_v0.7.zip` en tu carpeta personal. Usa el ZIP actualizado que contiene `camera_node.py`, `object_search.py` y `search_demo.py`. El ZIP anterior que solo trae cámara y YOLO no sirve para esta prueba.

| Ubuntu | ROS 2 | Python del sistema | Estado |
|---|---|---|---|
| 22.04 | Humble | 3.10 | Pasos preparados. Pendiente validar en un PC Humble. |
| 26.04 | Lyrical | 3.14 | Paquete, inferencia en CPU y flujo ROS probados en desarrollo. |

Los bloques usan Bash. Si un paso falla, revisa el primer error antes de seguir. Las instrucciones de cada terminal incluyen cómo activar ROS y el entorno virtual.

## 1. Identifica la distribución y prepara Ubuntu

En una terminal nueva ejecuta `ls /opt/ros` y copia **solo el bloque de tu instalación**. Cada bloque selecciona la distribución e instala los paquetes correspondientes.

**Ubuntu 22.04 · Humble**

```bash
DISTRO=humble
VENV_PKG=python3.10-venv
source "/opt/ros/$DISTRO/setup.bash" &&
sudo apt update &&
sudo apt install unzip "$VENV_PKG" python3-pip python3-opencv \
  python3-colcon-common-extensions "ros-$DISTRO-rclpy" \
  "ros-$DISTRO-sensor-msgs" "ros-$DISTRO-std-msgs" "ros-$DISTRO-std-srvs" \
  "ros-$DISTRO-ros2run" "ros-$DISTRO-ros2topic" \
  "ros-$DISTRO-ros2node" "ros-$DISTRO-cv-bridge" \
  "ros-$DISTRO-rqt-image-view" "ros-$DISTRO-rqt-graph"
```

**Ubuntu 26.04 · Lyrical**

```bash
DISTRO=lyrical
VENV_PKG=python3.14-venv
source "/opt/ros/$DISTRO/setup.bash" &&
sudo apt update &&
sudo apt install unzip "$VENV_PKG" python3-pip python3-opencv \
  python3-colcon-common-extensions "ros-$DISTRO-rclpy" \
  "ros-$DISTRO-sensor-msgs" "ros-$DISTRO-std-msgs" "ros-$DISTRO-std-srvs" \
  "ros-$DISTRO-ros2run" "ros-$DISTRO-ros2topic" \
  "ros-$DISTRO-ros2node" "ros-$DISTRO-cv-bridge" \
  "ros-$DISTRO-rqt-image-view" "ros-$DISTRO-rqt-graph"
```

## 2. Extrae y verifica el ZIP

El ZIP ya contiene la carpeta `computer_vision_ws/`. Si tienes otra carpeta con ese nombre, renómbrala antes de extraer para evitar mezclar versiones. En la misma terminal:

```bash
unzip -t "$HOME/RoboCup_Vision_AB_A_v0.7.zip" &&
unzip -n "$HOME/RoboCup_Vision_AB_A_v0.7.zip" -d "$HOME" &&
cd "$HOME/computer_vision_ws" &&
test -s src/robocup_vision/models/best.pt &&
test -f src/robocup_vision/robocup_vision/camera_node.py &&
test -f src/robocup_vision/robocup_vision/object_search.py &&
test -f src/robocup_vision/robocup_vision/search_demo.py &&
echo "OK: modelo y nodos del Módulo B presentes"
```

Si el ZIP tiene otro nombre, sustituye solo el nombre del archivo en los dos comandos de extracción. Si falta algún nodo, solicita el ZIP actualizado.

## 3. Crea el entorno e instala YOLO

```bash
cd "$HOME/computer_vision_ws" &&
/usr/bin/python3 -m venv --system-site-packages .venv_ros &&
touch .venv_ros/COLCON_IGNORE &&
source .venv_ros/bin/activate &&
python -m pip --version
```

La ruta de `pip` debe apuntar a `.venv_ros`. El entorno se crea una vez. En cada terminal nueva se vuelve a activar con `source .venv_ros/bin/activate` desde el workspace.

**Humble**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements.txt \
  'numpy<2' 'opencv-python==4.11.0.86'
```

**Lyrical**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements.txt
```

En Humble se limita NumPy para instalaciones de `cv_bridge` compiladas con NumPy 1.x. La instalación de PyTorch puede descargar varios paquetes grandes. Espera a que termine antes de compilar.

## 4. Prueba el modelo y compila

Primero prueba la conversión de imagen y la inferencia en CPU. En este paso y los siguientes, copia solo el bloque de tu distribución.

**Humble**

```bash
DISTRO=humble
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
python - <<'PY'
import numpy as np
from cv_bridge import CvBridge
from ultralytics import YOLO

frame = np.zeros((480, 640, 3), dtype=np.uint8)
bridge = CvBridge()
bridge.cvtype_to_name[16] = "8UC3"
msg = bridge.cv2_to_imgmsg(frame, encoding="bgr8")
assert np.array_equal(frame, bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8"))
model = YOLO("src/robocup_vision/models/best.pt")
model.predict(frame, device="cpu", verbose=False)
print("OK: BGR8 e inferencia en CPU")
print(model.names)
PY
```

**Lyrical**

```bash
DISTRO=lyrical
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
python - <<'PY'
import numpy as np
from cv_bridge import CvBridge
from ultralytics import YOLO

frame = np.zeros((480, 640, 3), dtype=np.uint8)
bridge = CvBridge()
bridge.cvtype_to_name[16] = "8UC3"
msg = bridge.cv2_to_imgmsg(frame, encoding="bgr8")
assert np.array_equal(frame, bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8"))
model = YOLO("src/robocup_vision/models/best.pt")
model.predict(frame, device="cpu", verbose=False)
print("OK: BGR8 e inferencia en CPU")
print(model.names)
PY
```

Si aparece `OK`, compila:

**Humble**

```bash
DISTRO=humble
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
python -m colcon build --symlink-install --packages-select robocup_vision &&
source install/setup.bash &&
ros2 pkg executables robocup_vision &&
head -n 1 install/robocup_vision/lib/robocup_vision/object_search
```

**Lyrical**

```bash
DISTRO=lyrical
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
python -m colcon build --symlink-install --packages-select robocup_vision &&
source install/setup.bash &&
ros2 pkg executables robocup_vision &&
head -n 1 install/robocup_vision/lib/robocup_vision/object_search
```

El listado debe incluir `camera_node`, `object_search` y `search_demo`. La última línea debe apuntar a `.venv_ros/bin/python` dentro del workspace.

## 5. Arranca el orquestador, la cámara y el Módulo B

Conecta la webcam y cierra los programas que la estén usando, incluidos los nodos de una prueba anterior. Abre una terminal por cada bloque. Copia solo la opción de tu distribución y deja abiertas las tres terminales.

**Terminal 1 · Orquestador de prueba**

**Humble**

```bash
DISTRO=humble
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
ros2 run robocup_vision search_demo
```

**Lyrical**

```bash
DISTRO=lyrical
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
ros2 run robocup_vision search_demo
```

Déjala abierta. Cuando inicies B, el orquestador mostrará la lista alfabética de clases del modelo. Escribe el nombre de una clase tal como aparece. Si cambias el modelo, reinicia B y el orquestador para ver la lista nueva.

**Terminal 2 · Cámara frontal**

**Humble**

```bash
DISTRO=humble
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
ros2 run robocup_vision camera_node --ros-args -p camera_index:=0
```

**Lyrical**

```bash
DISTRO=lyrical
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
ros2 run robocup_vision camera_node --ros-args -p camera_index:=0
```

La cámara abre al ejecutar este bloque y publica en `/camera/image_raw` desde ese momento. Si tu webcam captura desde `/dev/video2`, por ejemplo, cambia `camera_index:=0` por `camera_index:=2` en esta terminal.

**Terminal 3 · Módulo B**

**Humble**

```bash
DISTRO=humble
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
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

**Lyrical**

```bash
DISTRO=lyrical
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
source install/setup.bash &&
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

**Confianza de inferencia:** ambos comandos fijan explícitamente `confidence:=0.45`. Puedes cambiarlo, por ejemplo, a `confidence:=0.70` antes de copiar y pegar el bloque en la terminal. Este parámetro tiene prioridad sobre `DEFAULT_CONFIDENCE` de `detector.py`. Para cambiarlo después del inicio, detén el Módulo B con `Ctrl+C` y vuelve a ejecutar el bloque con el nuevo valor.

**Confirmación y tiempo:** los bloques requieren tres fotogramas consecutivos con cajas compatibles (IoU mínimo 0.30), separados como máximo 1 s. `request_timeout:=0.0` significa buscar sin plazo máximo por defecto; `camera_timeout:=5.0` detecta falta de imágenes y no es el plazo para encontrar el objeto. Los detalles y comandos por pedido están en el paso 8.

B escucha `/camera/image_raw` durante cada pedido. Cuando aparezca la lista de clases en el orquestador, el modelo ya está cargado y queda disponible para pedidos siguientes.

### Ajustar el umbral de confianza de inferencia del Módulo B

Puedes elegir una de estas dos formas. El valor inicial sigue siendo `0.45`.

**Opción 1 · Modificar el archivo a mano**

Abre este archivo desde el explorador de archivos con un editor de texto:

```text
/home/piero/computer_vision_ws/src/robocup_vision/robocup_vision/detector.py
```

También puedes abrir el mismo archivo desde la terminal:

```bash
nano /home/piero/computer_vision_ws/src/robocup_vision/robocup_vision/detector.py
```

Al principio del archivo encontrarás la configuración del umbral:

```python
DEFAULT_CONFIDENCE = 0.45
```

Por ejemplo, para usar `0.70`, cambia esa línea y guarda:

```python
DEFAULT_CONFIDENCE = 0.70
```

Si usas `nano`, guarda con `Ctrl+O`, confirma con Enter y sal con `Ctrl+X`. No necesitas modificar la definición de `__init__`.

**Opción 2 · Indicar el umbral al iniciar el Módulo B**

En la terminal 3, puedes usar este comando después de activar ROS y el entorno como indica el paso 5:

```bash
ros2 run robocup_vision object_search --ros-args \
  -p "model_path:=$PWD/src/robocup_vision/models/best.pt" \
  -p input_topic:=/camera/image_raw \
  -p confidence:=0.70
```

Este parámetro tiene prioridad sobre `DEFAULT_CONFIDENCE` para esa ejecución. Si lo omites, el Módulo B usa el valor del archivo `detector.py`.

**Aplicar el cambio:** detén el Módulo B de la terminal 3 con `Ctrl+C` y vuelve a iniciarlo. El umbral se carga al crear el detector; cambiar el archivo o ejecutar `ros2 param set` mientras sigue abierto no actualiza la inferencia. Al cargar el modelo, la terminal muestra el umbral utilizado. Puedes dejar la cámara abierta. Con la compilación `--symlink-install` del paso 4 no necesitas recompilar estos cambios de Python.

El valor debe estar entre `0.0` y `1.0`. Aumentarlo filtra detecciones de menor confianza, aunque también puede descartar objetos correctos. El valor de confianza es un puntaje del modelo, no una garantía de acierto.

**Detector continuo:** `ros_params.yaml` configura `yolo_node` cuando se inicia mediante `vision.launch.py`. Ese YAML no configura el Módulo B de esta guía. Los ejecutables que pasen su propio umbral a `ObjectDetector` usan ese valor en lugar de `DEFAULT_CONFIDENCE`.

## 6. Abre el visor y el gráfico

**Terminal 4 · Visor de cámara**

**Humble**

```bash
DISTRO=humble
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 run rqt_image_view rqt_image_view
```

**Lyrical**

```bash
DISTRO=lyrical
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 run rqt_image_view rqt_image_view
```

Antes de pedir el objeto, elige `/camera/image_raw` para confirmar que ya hay video. Durante la búsqueda, selecciona `/detections/image_annotated` para ver el resultado de YOLO. Si falta un tópico en el selector, actualízalo.

**Terminal 5 · Gráfico ROS**

**Humble**

```bash
DISTRO=humble
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 run rqt_graph rqt_graph
```

**Lyrical**

```bash
DISTRO=lyrical
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 run rqt_graph rqt_graph
```

En **Nodes/Topics (all)**, actualiza el gráfico. Debes ver:

- `/search_demo` → `/vision/search_request` → `/object_search`
- `/object_search` → `/vision/search_result` → `/search_demo`
- `/robocup_camera` → `/camera/image_raw`. Durante el pedido verás también la conexión desde ese tópico hacia `/object_search`.
- `/object_search` → `/detections/image_annotated`, con el visor conectado si seleccionaste ese tópico.

## 7. Haz la prueba y comprueba el mensaje

**Terminal 6 · Monitor de respuestas**

Antes de enviar el pedido, abre una terminal adicional para vigilar la respuesta y déjala escuchando. Elige el bloque de tu distribución. La opción `--full-length` muestra todo el JSON sin recortarlo con `...`.

**Humble**

```bash
DISTRO=humble
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 topic echo /vision/search_result --full-length
```

**Lyrical**

```bash
DISTRO=lyrical
source "/opt/ros/$DISTRO/setup.bash" &&
ros2 topic echo /vision/search_result --full-length
```

1. Escribe `spoon --timeout 60` y pulsa Enter en la **terminal 1**. Debe aparecer **Estamos buscando spoon**.
2. Mueve la cámara a mano y muestra una cuchara. En el monitor primero verás `searching`, progreso de confirmaciones y luego `found` si se confirma en tres fotogramas consistentes. Los dos mensajes deben tener el mismo `request_id`.
3. En la terminal 1 debe aparecer **Objeto detectado: spoon**. Esto confirma que el orquestador recibió el resultado mostrado en el tópico. El gráfico confirma las conexiones.
4. Prueba otra clase, como `bottle`. El resto de clases son `bowl`, `redbull`, `card`, `bag`, `pringles`, `rubik` y `fork`.

### Qué envía el detector y qué recibe el orquestador

El detector del Módulo B publica en `/vision/search_result` un mensaje ROS de tipo `std_msgs/msg/String`. El campo `data` contiene JSON. Primero publica `searching` con la clase y el `request_id`. Cuando confirma el objeto en varios fotogramas consecutivos, publica `found` con el mismo ID, el ID de la clase, la confianza, la caja `bbox`, el centro en píxeles, el tamaño de la imagen, `frame_id` y la marca de tiempo del fotograma.

El orquestador recibe ese mismo JSON y usa `request_id` para asociarlo con el pedido activo. Si el monitor muestra `found`, B publicó el resultado. Si además aparece **Objeto detectado** en la terminal del orquestador, este recibió y procesó el resultado.

Por defecto la búsqueda no tiene límite de tiempo; puedes indicar uno por pedido. Al confirmar el objeto, cancelar, agotar el plazo o fallar, B libera la búsqueda y deja de publicar video anotado. El visor puede conservar el último fotograma: no significa que B siga buscando. La cámara de la terminal 2 continúa en `/camera/image_raw`. Usa `cancelar` para abandonar una búsqueda sin reiniciar nodos.

## 8. Controlar la búsqueda y verificar esta actualización

Los siguientes comandos se escriben **en la terminal 1 de `search_demo`**, no en una terminal Bash nueva:

| Comando | Acción |
|---|---|
| `spoon` | Busca con el plazo general configurado al arrancar B. |
| `buscar spoon --timeout 60` | Misma búsqueda, hasta 60 s; termina antes si confirma el objeto. |
| `spoon --timeout 0` | Busca sin límite de tiempo hasta encontrar, cancelar o fallar. |
| `cancelar` | Solicita cancelar el pedido activo y espera la respuesta ROS `cancelled`. |
| `ayuda` | Muestra los comandos. |

`buscar` es opcional: `spoon --timeout 60` y `buscar spoon --timeout 60` son alternativas de la misma operación. El tiempo se expresa en segundos, admite decimales y debe ser finito y no negativo. Si omites `--timeout`, se utiliza `request_timeout` del arranque. El valor por pedido tiene prioridad y no cambia el de los siguientes pedidos. No puedes ampliar un plazo ya activo: cancela y solicita de nuevo. El tiempo empieza después de cargar el modelo y preparar la captura/suscripción, al aceptar el pedido.

**B sigue siendo puntual:** al confirmar el objeto devuelve `found` y termina. No se añadió `--continuo` a B; ese modo corresponde al reconocimiento de A. El plazo es un máximo de búsqueda, no una obligación de mantener video después de encontrar.

### Parámetros visibles de la terminal 3

| Parámetro | Valor inicial | Qué controla |
|---|---|---|
| `confidence` | 0.45 | Umbral de inferencia YOLO. |
| `confirmation_frames` | 3 | Fotogramas consecutivos necesarios para confirmar. `1` recupera la respuesta con un solo fotograma. |
| `confirmation_iou` | 0.30 | Superposición mínima de cajas entre fotogramas para acumular confirmaciones. |
| `max_confirmation_gap` | 1.0 s | Separación máxima de procesamiento y de captura entre confirmaciones. |
| `request_timeout` | 0.0 s | Plazo general; `0` permite búsqueda sin límite. |
| `camera_timeout` | 5.0 s | Tiempo sin fotogramas nuevos válidos antes de `error/camera_no_frames`. |

Un fotograma sin la clase buscada, una caja sin superposición suficiente o una separación excesiva reinicia la confirmación. Las marcas de tiempo repetidas, nulas, antiguas o anteriores al pedido no se cuentan. Con varios objetos de la misma clase se prioriza la continuidad de la caja; esto es una heurística de consistencia, no un identificador persistente ni seguimiento completo. Si el robot gira muy rápido, una cámara lenta o cajas inestables pueden impedir confirmar: primero prueba en reposo y luego calibra con el equipo de Navegación. Un YOLO muy lento puede necesitar aumentar `max_confirmation_gap`.

Cambiar parámetros de arranque requiere reiniciar B; `ros2 param set` no actualiza la configuración ya cargada. `--timeout` sí se elige sin reiniciar para cada nuevo pedido. Ajustar el plazo no cambia el umbral, el número de confirmaciones ni la vigilancia de cámara. No asumas que tres fotogramas convierten el puntaje YOLO en una probabilidad de acierto.

### Prueba física antes de pasar a A→B

1. Reinicia `search_demo` y B con los bloques del paso 5. Mantén una única cámara frontal y abre el monitor del paso 7.
2. Pide `spoon --timeout 60` y muestra la cuchara estable. Comprueba `searching`, progreso (1/3, 2/3) y `found` con el mismo ID. El progreso puede ser rápido: observa el monitor o el contador del visor.
3. Pide `bottle --timeout 5` sin mostrar una botella, con cámara activa: debe terminar con `timeout`. Después acepta un nuevo pedido sin reiniciar.
4. Pide `spoon --timeout 0`, mantén el objeto fuera del encuadre durante más de 30 s y escribe `cancelar`: debe llegar `cancelled` y la cámara original seguir transmitiendo. No debe haber un timeout general de 30 s.
5. Solicita otra clase después de cancelar. Debe empezar en cero confirmaciones y funcionar normalmente.
6. Durante una búsqueda detén solo el publicador de cámara: tras unos 5 s debe aparecer `error/camera_no_frames`. Reinicia la cámara y comprueba que B acepta un nuevo pedido.
7. Para estudiar detecciones aisladas, puedes subir temporalmente `confirmation_frames` a 10: una aparición breve no debe producir `found` si no reúne diez confirmaciones. Luego vuelve a 3. No necesitas grabar métricas para la primera integración; informa qué pasos pasaron y cualquier error.

**Resultados terminales:** `found`, `cancelled`, `timeout`, `error` o `rejected` para el pedido correspondiente. Los mensajes `searching` de progreso no finalizan la búsqueda. El orquestador real debe iniciar un barrido solo una vez por pedido, no ante cada mensaje de progreso.

### Pruebas automáticas

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ROS_DOMAIN_ID=89 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
python -m unittest discover -s src/robocup_vision/test -v
```

Prueban lógica y comunicación de nodos ROS en el mismo proceso con detecciones sintéticas. No sustituyen webcam, Humble ni la red entre PCs. Para un robot que ya terminó de girar, el orquestador debe enviar cancelación y esperar la respuesta de B; Visión no deduce una vuelta completa por el paso del tiempo ni publica órdenes de movimiento.

## Problemas habituales

| Problema | Qué hacer |
|---|---|
| `Package 'robocup_vision' not found` | Pega el bloque completo en la terminal que falló. Si falta `install/setup.bash`, vuelve a compilar en el paso 4. |
| ROS encuentra el paquete, pero no `search_demo` u `object_search` | Confirma que el ZIP contiene los dos archivos del paso 2 y recompila. |
| `ensurepip is not available` | Instala el paquete `venv` de tu versión de Python del paso 1 y repite el paso 3. |
| `apt update` dice `not valid yet` | Comprueba la sincronización del reloj con `timedatectl status` y vuelve a intentar cuando el reloj esté sincronizado. |
| La cámara no abre | Cierra los procesos que la estén usando, ejecuta `ls -l /dev/video*` y comprueba el índice. |
| Solo aparece `searching` | Revisa el contador de confirmaciones, el plazo y la estabilidad de las cajas. Comprueba primero el video en `/camera/image_raw` y que B se inició con `input_topic:=/camera/image_raw`. Luego revisa el video anotado y muestra un objeto bien iluminado de la clase pedida. |
| `camera_no_frames` | Revisa publicador, tópico, dominio ROS y relojes. Los fotogramas deben tener timestamps nuevos válidos. No es un resultado de objeto ausente. |
| `cancelar` no libera el pedido | Verifica que reiniciaste también `search_demo`; la demo espera `cancelled` con el ID activo. Si B se cerró o perdió conexión, reinicia ambos; no hay recuperación distribuida automática tras reinicios. |
| Faltan conexiones en el gráfico | Comprueba que el orquestador, la cámara y B sigan abiertos, pulsa actualizar y usa la misma distribución y el mismo `ROS_DOMAIN_ID` en todas las terminales. |

Para sustituir la demo por el orquestador del equipo, consulta [Orquestador real y Módulo B](Orquestador_Real_Modulo_B.md).

## Prueba conjunta A→B

Para una sesión con una sola cámara y un único orquestador de prueba, sigue [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md). Esa demo sustituye a las demos individuales; no arranques ambas a la vez. Las guías individuales siguen sirviendo para diagnóstico.

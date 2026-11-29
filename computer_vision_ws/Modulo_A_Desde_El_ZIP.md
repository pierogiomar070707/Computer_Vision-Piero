> Desde GitHub, instala con [Lyrical](docs/instalacion_lyrical.md) o [Humble](docs/instalacion_humble.md). Los pasos de extracción ZIP siguientes corresponden al formato de entrega anterior. Para el flujo actual usa [prueba A+B](docs/prueba_a_b.md).

# Módulo A desde el ZIP · Registro y reconocimiento por ROS

Objetivo: escribir un nombre o ID en una terminal que emula al orquestador, registrar el rostro con la cámara frontal y comprobar la respuesta ROS. Después buscar ese mismo ID, incluso tras reiniciar A. No necesitas ejecutar HRI, Navegación ni Garra para esta prueba.

**Estado:** el usuario informó funcionamiento satisfactorio de A en Lyrical. Las pruebas detalladas con dos personas y Humble siguen pendientes de documentar; ver el estado de validación. Lee [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md). Si ya trabajas en `/home/piero/computer_vision_ws`, no vuelvas a extraer el ZIP sobre esa carpeta: comienza por el paso 3 para comprobar/descargar modelos y compila en el paso 4.

| Ubuntu | ROS | Python | Estado de esta entrega |
|---|---|---|---|
| 22.04 | Humble | 3.10 | Instrucciones preparadas; pruebas en ese equipo pendientes. |
| 26.04 | Lyrical | 3.14 | Compilación y pruebas automáticas locales realizadas. Webcam facial pendiente. |

## 1. Preparar un equipo nuevo

Ejecuta `ls /opt/ros`. ROS 2 debe estar instalado. Copia **solo la primera línea que corresponde a tu equipo** y después el bloque común en esa misma terminal.

```bash
VISION_ROS_DISTRO=humble
```

O, para Ubuntu 26.04:

```bash
VISION_ROS_DISTRO=lyrical
```

Bloque común:

```bash
source "/opt/ros/$VISION_ROS_DISTRO/setup.bash" &&
sudo apt update &&
sudo apt install unzip python3-venv python3-pip python3-colcon-common-extensions \
  libgl1 libglib2.0-0 "ros-$VISION_ROS_DISTRO-rclpy" \
  "ros-$VISION_ROS_DISTRO-sensor-msgs" "ros-$VISION_ROS_DISTRO-std-msgs" \
  "ros-$VISION_ROS_DISTRO-std-srvs" "ros-$VISION_ROS_DISTRO-cv-bridge" \
  "ros-$VISION_ROS_DISTRO-ament-index-python" \
  "ros-$VISION_ROS_DISTRO-ros2run" "ros-$VISION_ROS_DISTRO-ros2topic" \
  "ros-$VISION_ROS_DISTRO-ros2node" \
  "ros-$VISION_ROS_DISTRO-rqt-image-view" "ros-$VISION_ROS_DISTRO-rqt-graph"
```

## 2. Extraer y crear el entorno

Coloca el ZIP recibido en tu carpeta personal y sustituye su nombre en estos comandos si es distinto. El ZIP ya contiene `computer_vision_ws/`. Si esa carpeta existe, usa la copia existente o renómbrala antes de extraer para no mezclar versiones.

```bash
unzip -t "$HOME/RoboCup_Vision_AB_A_v0.7.zip" &&
unzip -n "$HOME/RoboCup_Vision_AB_A_v0.7.zip" -d "$HOME" &&
cd "$HOME/computer_vision_ws" &&
/usr/bin/python3 -m venv --system-site-packages .venv_ros &&
touch .venv_ros/COLCON_IGNORE &&
source .venv_ros/bin/activate
```

Instala dependencias de A. No instales simultáneamente `opencv-contrib-python`, `opencv-python-headless` u otras variantes de OpenCV en este entorno; A usa el mismo `opencv-python` que B.

**Humble:**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements-face.txt \
  'numpy<2' 'opencv-python==4.11.0.86'
```

**Lyrical:**

```bash
cd "$HOME/computer_vision_ws" &&
source .venv_ros/bin/activate &&
python -m pip install -r src/robocup_vision/requirements-face.txt
```

Esto instala A sin necesitar YOLO. Para B instala además las dependencias de su propia guía, manteniendo en Humble los límites NumPy/OpenCV indicados. Si B ya funciona, conserva su entorno y pasa al siguiente paso.

## 3. Descargar y verificar los modelos faciales

En una terminal normal, sin necesidad de activar ROS:

```bash
cd "$HOME/computer_vision_ws" &&
python3 scripts/descargar_modelos_a.py &&
python3 scripts/descargar_modelos_a.py --check
```

Debe mostrar `OK` para YuNet y SFace. Los archivos se guardan en `src/robocup_vision/models/`. La revisión, las URLs oficiales, tamaños y hashes están en `src/robocup_vision/config/face_models.json`. La descarga de SFace ocupa unos 39 MB. No se descargan modelos al aceptar un pedido ROS.

Si hay un problema de Internet, descarga las URLs de ese JSON desde otro equipo y copia los dos archivos ONNX a `models/`. Ejecuta `--check` después: un archivo que solo contiene un puntero de Git LFS no es el modelo y será rechazado. No continúes con la prueba facial si falta un modelo.

## 4. Compilar

En una terminal elige la distribución con una de las dos líneas:

```bash
VISION_ROS_DISTRO=lyrical
```

En Humble usa `VISION_ROS_DISTRO=humble`. Después:

```bash
cd "$HOME/computer_vision_ws" &&
source "/opt/ros/$VISION_ROS_DISTRO/setup.bash" &&
source .venv_ros/bin/activate &&
python -m colcon build --symlink-install --packages-select robocup_vision &&
source install/setup.bash &&
ros2 pkg executables robocup_vision
```

Deben aparecer `person_registry`, `person_demo`, `camera_node` y los ejecutables anteriores de B. Es necesario recompilar al añadir ejecutables nuevos. Los cambios posteriores en Python con `--symlink-install` requieren reiniciar el nodo; los cambios de `setup.py`, instalación o nuevos archivos de datos requieren recompilar.

## 5. Arrancar orquestador, cámara y A

Abre una terminal por cada bloque. El helper `source scripts/entorno_vision.bash` carga ROS, el entorno virtual y el workspace en cada una. La variable del paso 4 no se conserva en terminales nuevas. El helper detecta la distribución instalada si hay una sola; si hay varias, usa `source scripts/entorno_vision.bash humble` o `... lyrical` en todos los bloques.

Para una prueba local, deja el mismo `ROS_DOMAIN_ID` en todas las terminales. Al conectar HRI, acuerden la distribución y la red; el repositorio HRI de referencia usa dominio 12. Exportarlo en una sola terminal no configura las demás.

**Terminal 1 · Orquestador de prueba de A**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision person_demo
```

**Terminal 2 · Cámara frontal compartida**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision camera_node --ros-args -p camera_index:=0
```

Si la cámara ya está publicando desde B o desde otro equipo, conserva ese publicador y no abras otro. Para `/dev/video2` prueba `camera_index:=2`.

**Terminal 3 · Visión A**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run robocup_vision person_registry --ros-args \
  -p input_topic:=/camera/image_raw \
  -p "model_dir:=$PWD/src/robocup_vision/models" \
  -p "data_dir:=$HOME/.local/share/robocup_vision/prueba_a_01" \
  -p face_detection_confidence:=0.80 \
  -p recognition_threshold:=0.45 \
  -p recognition_margin:=0.05 \
  -p registration_samples:=5 \
  -p registration_consistency:=0.45 \
  -p sample_interval:=0.3 \
  -p confirmation_frames:=3 \
  -p request_timeout:=30.0 \
  -p camera_timeout:=5.0
```

El nodo muestra parámetros y cantidad de registros al iniciar. Carga los modelos al recibir la primera solicitud. Usa la misma carpeta `prueba_a_01` si quieres recuperar registros después del reinicio. Para otra misión con personas diferentes, cambia esa carpeta a `prueba_a_02`, por ejemplo; no reutilices IDs de otras personas en una carpeta anterior.

**Terminal 4 · Monitor ROS de respuestas**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 topic echo /vision/person_result --full-length
```

**Terminal 5 · Visor opcional**

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run rqt_image_view rqt_image_view
```

Selecciona `/camera/image_raw` para comprobar la cámara antes de pedir algo. Durante registro o reconocimiento, selecciona `/vision/person/image_annotated`. Ese video se publica solo durante la operación y puede quedar congelado al terminar; la cámara original continúa.

## 6. Registrar a Piero y confirmar ROS

**Hay dos alternativas para hacer el mismo registro de una persona. Elige una; no ejecutes ambas para registrar a Piero otra vez.**

**Alternativa A · Tú indicas el ID (simula el orquestador real):** en la terminal 1 escribe:

```text
registrar_id invitado_1 Piero --timeout 60
```

Aquí `invitado_1` es el identificador que vincula rostro, datos de HRI y pedidos; `Piero` es el nombre. Dos invitados pueden llamarse Piero y tener IDs distintos. En el robot el orquestador asigna el ID: la persona no tiene que decirlo ni escribirlo.

**Alternativa B · Solo indicas el nombre y la demo genera el ID automáticamente:**

```text
registrar Piero --timeout 60
```

Esta alternativa realiza el mismo registro facial. La demo genera un ID como `persona_...` y lo muestra en la terminal. Conserva ese ID para reconocer después, o usa `reconocer ultimo`. No se guarda bajo el ID literal `invitado_1` a menos que uses la alternativa A.

En ambos ejemplos, `--timeout 60` permite hasta **60 segundos** para completar ese registro. Puedes cambiarlo antes de enviar el comando. No obliga a esperar 60 segundos: si se completa antes, responde de inmediato.

Colócate solo frente a la cámara, con el rostro visible, suficientemente cerca y bien iluminado. Mantén la posición durante la captura; puedes variar ligeramente el ángulo sin salir del encuadre. A debe publicar `registering`, progreso y luego `registered`, con el `person_id` elegido o generado y el mismo `request_id`. La terminal 1 debe mostrar **Persona registrada**.

No hay que pulsar E ni editar archivos. El registro requiere cinco muestras espaciadas y coherentes, no cinco personas ni cinco solicitudes. Si aparecen varios rostros o una imagen no apta, la captura de muestras se reinicia; si las muestras cambian de identidad, el pedido se rechaza. El registro se escribe solo cuando se completa.

**Variante del mismo registro cuando aún no se conoce el nombre:**

```text
registrar_id invitado_2 --timeout 60
```

Se asocia el rostro al ID `invitado_2` sin nombre. HRI puede conservar el nombre más tarde con ese mismo ID; no hace falta otro registro facial. Esta variante sirve para otra persona o prueba, no para duplicar el registro que acabas de completar.

**Comandos auxiliares (no registran personas):**

| Comando | Acción |
|---|---|
| `ayuda` | Muestra las alternativas de registro, reconocimiento y plazos. |
| `cancelar` | Cancela la operación activa, sin borrar registros ya guardados. |

### Volver a registrar el mismo ID: actualizar, sin duplicar

Para repetir la captura después de un cambio o una prueba, vuelve a ejecutar:

```text
registrar_id invitado_1 Piero --timeout 60
```

Si `invitado_1` ya existe, A captura muestras nuevas y **reemplaza su único registro únicamente al completar y guardar la captura**. No agrega otro registro ni acumula las muestras anteriores. La respuesta sigue siendo `registered`, con `updated_existing=true`, y la demo muestra **Registro actualizado**. En un primer registro ese campo es `false`.

Mientras captura, el registro anterior permanece guardado. Si cancelas, se acaba el tiempo, hay ambigüedad o falla el procesamiento/guardado, se conserva el anterior. Si omites el nombre al repetir (`registrar_id invitado_1 --timeout 60`), conserva el nombre anterior; si envías otro nombre, lo actualiza al completar el registro.

`registrar Piero` genera un ID nuevo cada vez: no utiliza el nombre para localizar y actualizar registros. Para actualizar el existente usa `registrar_id` con su ID. El mismo rostro bajo otro ID puede rechazarse como `face_already_registered`; volver a registrar el mismo ID no se rechaza por coincidir con su propio rostro. Una coincidencia con un ID distinto sigue bloqueando el registro para no duplicar identidades.

La demo genera un `request_id` nuevo en cada comando. Si un cliente ROS repite exactamente el mismo pedido con el mismo `request_id`, recibe la respuesta guardada de esa operación y no inicia otra captura; para re-registrar debe crear una operación nueva conservando el `person_id`.

## 7. Reconocer después y verificar persistencia

Sal del encuadre. Pide en la terminal 1:

```text
reconocer invitado_1 --timeout 90
```

Cambia `90` por el máximo de segundos que quieras permitir en esta búsqueda. Si registraste con `registrar Piero` (ID automático), usa en su lugar:

```text
reconocer ultimo --timeout 90
```

También puedes sustituir `ultimo` por el ID que imprimió la demo. No escribas solo `reconocer Piero`: el reconocimiento utiliza el ID, porque el nombre podría repetirse.

Debe publicar `searching`. Regresa solo al encuadre: después de tres fotogramas procesados con coincidencia debe aparecer `found` y **Persona reconocida**. El resultado incluye similitud y caja en píxeles. El alias `ultimo` solo está disponible si completaste el registro en esta misma demo.

Después detén solo A con `Ctrl+C`, reinícialo con el mismo bloque y el mismo `data_dir` y repite `reconocer invitado_1`. A debe cargar el registro sin volver a registrar a Piero. Si reinicias la demo, usa el ID explícito porque su alias `ultimo` no persiste.

Registra después a una segunda persona con otro ID y repite. Comprueba también que otra persona no produce `found` para `invitado_1`. Son comprobaciones físicas necesarias; los tests con vectores sintéticos no las reemplazan.

### Dos modos de reconocimiento: puntual y continuo

**Puntual (comportamiento anterior):**

```text
reconocer invitado_1 --timeout 90
```

Busca durante un máximo de 90 s. Al confirmar la identidad devuelve `found`, termina el pedido y deja de publicar el video anotado. El visor conserva el último fotograma; `/camera/image_raw` sigue transmitiendo. Si no la confirma dentro del plazo, devuelve `timeout`.

**Continuo (inferir y ver la etiqueta durante todo el plazo):**

```text
reconocer invitado_1 --continuo --timeout 90
```

Si usaste ID automático, puedes ejecutar:

```text
reconocer ultimo --continuo --timeout 90
```

Este modo sigue procesando aunque reconozca a la persona. Durante los 90 s, publica video en `/vision/person/image_annotated` y estados ROS `observation`:

| `observation_state` | Significado |
|---|---|
| `recognized` | Identidad confirmada; aparece el nombre/ID en la imagen. |
| `unconfirmed` | Coincidencia aún sin completar las confirmaciones necesarias. |
| `not_visible` | No hay rostro detectado. |
| `not_matched` | Rostro sin coincidencia o sin calidad suficiente; revisar `reason`. |
| `ambiguous` | Más de un rostro visible. |

La etiqueta de identidad solo se dibuja en fotogramas confirmados: si la persona sale o no coincide, no conserva su nombre sobre otra cara. Al reaparecer, debe volver a completar las confirmaciones. No identifica automáticamente todas las personas de una escena; busca el ID solicitado y requiere un solo rostro visible.

Durante el modo continuo no se emite `found`: las coincidencias son observaciones de progreso y el pedido permanece activo. Al vencer el plazo devuelve `completed` con `reason=duration_elapsed`, incluso si nunca hubo coincidencias. `completed` significa que terminó la sesión, no que encontró a la persona. `cancelar` termina antes con `cancelled`. La falta de imágenes sigue terminando con `error/camera_no_frames`.

El plazo se cuenta desde la aceptación del pedido, no desde la primera coincidencia, y no se renueva al reconocer. Al finalizar o fallar, el visor anotado vuelve a conservar el último fotograma; consulta el estado ROS y el tópico original para distinguir eso de inferencia activa.

Para aplicar esta actualización, reinicia A (`person_registry`) y la demo (`person_demo`). Puedes mantener la cámara abierta; con `--symlink-install` no hace falta recompilar estos cambios de Python.

## 8. Qué ajustar y cómo aplicarlo

### Tiempo por operación, sin reiniciar A

La opción final `--timeout SEGUNDOS` funciona con las tres formas de pedido:

| Pedido de la terminal 1 | Tiempo máximo de esa operación |
|---|---|
| `registrar Piero --timeout 60` | 60 s para registrar con ID automático. |
| `registrar_id invitado_1 Piero --timeout 60` | 60 s para el mismo registro con ID explícito. |
| `reconocer invitado_1 --timeout 90` | 90 s para buscar ese rostro. |
| `reconocer ultimo --timeout 120` | 120 s para buscar el último ID registrado. |

El valor debe ser positivo y finito; se admiten decimales como `--timeout 45.5`. Se aplica solo al nuevo pedido y se envía por ROS como `timeout_sec`. El monitor y A muestran el plazo efectivo. En reconocimiento puntual es un máximo para encontrar; en continuo es la duración de la sesión de inferencia. Si omites `--timeout`, se usa el parámetro general `request_timeout` del arranque de A (30 s en el bloque del paso 5).

Para dar 90 segundos por defecto a todas las operaciones sin opción explícita, cambia en el comando de la terminal 3:

```text
-p request_timeout:=90.0
```

Eso requiere reiniciar A. El plazo por pedido tiene prioridad sobre ese valor general. No se cambia el plazo de un pedido ya activo: escribe `cancelar` y envía otro pedido con el tiempo nuevo. Los modelos se cargan antes de aceptar el pedido; el plazo mide el procesamiento activo, no la descarga ni la carga inicial del modelo.

**No confundir los tiempos:** `--timeout` es el máximo para completar la operación; `sample_interval` controla separación de muestras; `camera_timeout` sigue detectando falta de imágenes. Por ejemplo, una búsqueda de 90 s puede terminar antes con `camera_no_frames` si la cámara deja de publicar durante 5 s. El registro y el reconocimiento puntual finalizan en cuanto se confirman. El reconocimiento continuo continúa hasta su plazo o cancelación, salvo error.

### Parámetros de inferencia y captura

Modifica los parámetros visibles en el comando de la terminal 3 y reinicia A. No se aplican a A los cambios en `DEFAULT_CONFIDENCE` de `detector.py`; ese archivo corresponde a objetos/B.

| Parámetro | Inicial | Significado |
|---|---|---|
| `face_detection_confidence` | 0.80 | Puntaje mínimo de YuNet para detectar un rostro. |
| `recognition_threshold` | 0.45 | Similitud coseno mínima con la identidad guardada. No es probabilidad. |
| `recognition_margin` | 0.05 | Diferencia mínima respecto a otras identidades guardadas. |
| `registration_consistency` | 0.45 | Similitud mínima entre muestras del nuevo registro. |
| `registration_samples` | 5 | Muestras válidas necesarias para registrar. |
| `sample_interval` | 0.3 s | Separación mínima entre muestras. |
| `confirmation_frames` | 3 | Confirmaciones consecutivas para reconocer. |
| `request_timeout` | 30 s | Plazo general de A si el pedido no indica `timeout_sec` / `--timeout`. No configura B. |
| `camera_timeout` | 5 s | Falta de imágenes nuevas válidas antes de informar error. |
| `min_face_size` | 60 px | Tamaño mínimo del rostro para extraer características. |
| `min_blur` | 30.0 | Varianza mínima del Laplaciano; filtro heurístico de desenfoque. |
| `processing_hz` | 5.0 | Frecuencia máxima de procesamiento. |

Estos valores son iniciales y no están calibrados para todas las cámaras, distancias o personas. Primero verifica iluminación, enfoque y encuadre antes de bajar umbrales. Registro y reconocer conservan la condición de un solo rostro. Para localizar un ID entre varios rostros usa la nueva acción `locate` / comando `localizar`, descrita en Localizacion_Destinatario.md.

## 9. Gráfico, pruebas automáticas y conexión con B

Gráfico opcional:

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ros2 run rqt_graph rqt_graph
```

En **Nodes/Topics (all)** verifica `person_demo` → `/vision/person_request` → `person_registry` y la respuesta inversa por `/vision/person_result`. Durante un pedido aparece la conexión de `/camera/image_raw` hacia A. Al terminar, A libera la suscripción sin cerrar la cámara.

Tests automáticos (se ejecutan en un dominio separado para no interferir con la misión):

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash &&
ROS_DOMAIN_ID=89 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST \
python -m unittest discover -s src/robocup_vision/test -v
```

Son pruebas de lógica y mensajes ROS con datos sintéticos; no usan rostros reales ni demuestran comunicación con otro PC. Después de validar A, puedes dejar la cámara abierta y seguir el inicio de B desde su guía, sin abrir una segunda cámara. A y B tienen tópicos anotados distintos y pueden permanecer inactivos a la espera de órdenes. La secuencia de misión completa todavía corresponde al orquestador real.

## 10. Problemas frecuentes

| Síntoma | Qué revisar |
|---|---|
| No aparece `person_registry` | Recompila en el paso 4 y carga `install/setup.bash` en esa terminal. |
| `error` y falta un ONNX | Ejecuta la descarga y `--check`; verifica `model_dir`. |
| `camera_no_frames` | Cámara activa, tópico correcto, dominio ROS igual y marcas de tiempo del mismo reloj. A descarta fotogramas viejos o anteriores al pedido; cero timestamps no sirven para una secuencia repetida. |
| `multiple_faces` | Deja una sola persona visible; no selecciona automáticamente al rostro más grande. |
| `face_too_small` / `blurry_face` | Acércate, mejora iluminación y enfoque. |
| `inconsistent_face_samples` | Repite con un nuevo pedido y una sola persona estable. No se guardó ese registro incompleto. |
| `face_already_registered` | El rostro coincide con un ID existente; reconoce ese ID o usa una carpeta de otra misión si estás probando desde cero. Puede requerir calibración si es otra persona. |
| Repetir un ID existente | Ahora actualiza su único registro al completar; reinicia A y la demo si todavía ves el antiguo error `person_id_already_registered`. |
| `unknown_person_id` | Comprueba el ID y el mismo `data_dir` usado al registrar. |
| `target_not_matched` | A aún no confirma a la persona; revisa encuadre y calibración antes de asumir una falla de ROS. |
| Cambiar `ros2 param set` no afecta inferencia | Parámetros cargados al inicio. Detén y reinicia A con el valor nuevo. |
| Cámara anotada queda quieta al terminar | Esperado tras `found` puntual o tras finalizar/cancelar/fallar el continuo; cambia a `/camera/image_raw`. Para mantener inferencia durante un plazo usa `--continuo`. |

Para conectar un orquestador distinto, usa [Orquestador_Real_Modulo_A.md](Orquestador_Real_Modulo_A.md). Para entregar a otra persona o IA, incluye [LEEME_PRIMERO.md](LEEME_PRIMERO.md), [CONTEXTO_PARA_IA.md](CONTEXTO_PARA_IA.md) y [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md).

## Prueba conjunta A→B

Para una sesión con una sola cámara y un único orquestador de prueba, sigue [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md). Esa demo sustituye a las demos individuales; no arranques ambas a la vez. Las guías individuales siguen sirviendo para diagnóstico.

## Localización entre varios rostros (AB-v0.7)

A añade `localizar invitado_1 --timeout 90` (o `localizar ultimo --timeout 90`) a `person_demo`. Siempre es continuo y utiliza la acción ROS `locate`. El registro debe hacerse uno a uno; después puedes mostrar varios rostros para localizar al ID objetivo. No cambian `registrar`, `registrar_id` ni `reconocer`.

Para el recorrido del objeto y la persona utiliza la demo común, no la individual: [Localizacion_Destinatario.md](Localizacion_Destinatario.md) explica `agarrado` → `regreso_sala` → `localizar_destinatario` → parada simulada. Esta ampliación exige reiniciar A y la demo correspondiente. B y la cámara pueden permanecer abiertos si no tienen tareas activas; no dupliques orquestadores.

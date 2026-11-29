# Integrar el orquestador real con B · Contrato AB-v0.5

B busca una clase por pedido, confirma en varios fotogramas y responde por ROS con el mismo `request_id`. Admite cancelación y plazo opcional. El orquestador real sustituye a `search_demo`; no ejecutarlos como dos emisores de órdenes de la misma misión. Para instalar/prueba física, sigue [Modulo_B_Desde_El_ZIP.md](Modulo_B_Desde_El_ZIP.md), con bloques para Humble y Lyrical.

El puente `hri_vision_bridge` traduce la clase de texto de HRI al pedido JSON de B y devuelve el resultado confirmado por `/detected_object`. Para usarlo sigue [Integracion_HRI_Vision.md](Integracion_HRI_Vision.md).

## 1. Interfaces

| Interfaz | Tipo | Dirección |
|---|---|---|
| `/vision/search_request` | `std_msgs/msg/String`, JSON en `data` | Orquestador → B |
| `/vision/search_result` | `std_msgs/msg/String`, JSON en `data` | B → orquestador |
| `/vision/list_classes` | Servicio `std_srvs/srv/Trigger` | Devuelve lista JSON en `message`, y `success`. |
| `/camera/image_raw` | `sensor_msgs/msg/Image` | Cámara frontal → B mientras hay pedido |
| `/detections/image_annotated` | `sensor_msgs/msg/Image` | B → visor durante la búsqueda |

Nodo: `/object_search`. Solicitudes y respuestas: fiable, volátil, profundidad 10. Entrada de cámara: perfil sensor data. Configurables al arranque: `request_topic`, `result_topic`, `input_topic`, `annotated_topic`. El servicio de clases conserva su nombre indicado. Suscribirse a resultados antes de pedir, esperar descubrimiento del suscriptor de B y usar la misma distribución ROS y configuración de red/dominio acordadas. Los tests locales no certifican la red entre PCs.

## 2. Solicitar búsqueda

El contrato anterior sigue siendo válido:

```json
{"request_id":"pedido-001","class_name":"spoon"}
```

Ahora también puedes explicitar acción y plazo:

```json
{"request_id":"pedido-002","action":"search","class_name":"spoon","timeout_sec":60.0}
```

`action` omitido significa `search`. `request_id`: texto no vacío, máximo 128 caracteres; nuevo para cada operación. `class_name`: texto no vacío de hasta 128 caracteres; se normaliza a minúsculas y debe existir en el modelo. Las clases incluidas son `bottle`, `bowl`, `redbull`, `card`, `bag`, `pringles`, `rubik`, `fork`, `spoon`. `redbull_can`, `rubik_cube` y `cup` no son clases del peso actual. Corregir aliases de HRI y las claves de ubicaciones asociadas.

`timeout_sec` es opcional: número finito >= 0. **0 significa sin límite**. Si se omite, usa `request_timeout` del nodo (0.0 por defecto). Este valor corresponde al plazo para confirmar el objeto, no a duración mínima de video. El tiempo empieza al aceptar la búsqueda, después de preparar modelo/captura. El resultado exitoso puede llegar antes; configurar un plazo no mantiene B infiriendo después de `found`.

No necesita conocer nombre ni ID de persona: esa asociación la conserva el orquestador con el pedido. Puedes enviar `confidence` entre 0 y 1 para ese pedido. Con `continuous: true`, B publica observaciones hasta la cancelación o el plazo. La confirmación temporal se configura al arrancar B.

## 3. Cancelar

Publicar en el mismo tópico, con el **ID de la búsqueda activa**:

```json
{"request_id":"pedido-002","action":"cancel"}
```

No requiere clase. Si coincide, termina el pedido con `cancelled`, conserva la clase y el ID originales y libera la captura/suscripción. La respuesta conserva `action=search`, pues informa el fin de la operación original. Cancelar otro ID devuelve `rejected/no_matching_active_request` sin afectar al activo. El orquestador debe esperar el resultado antes de iniciar otra búsqueda. Si ya llegó un resultado terminal, no hay operación activa que cancelar.

En la carrera entre cancelación y detección se aplica el primer evento que B procesa: si `found` ya terminó el pedido, el cancel posterior se rechaza. No interpretar esto como una segunda búsqueda fallida ni deshacer un resultado terminal ya procesado. El orquestador conoce si completó el giro y puede registrar ese motivo al solicitar cancelación; B no calcula grados de rotación ni controla movimiento.

## 4. Respuestas y transiciones

Las respuestas válidas incluyen `request_id`, `class_name`, `action=search`, `timeout_sec` efectivo y `status`. Los rechazos de mensajes ilegibles o cancel inválido pueden tener identificadores vacíos y otra acción. Ignorar campos adicionales desconocidos.

| Estado | Significado | Orquestador |
|---|---|---|
| `searching` | Pedido aceptado o progreso. No terminal. | Registrar y comenzar barrido solo una vez por ID; no reiniciarlo con cada progreso. |
| `observation` | En búsqueda continua indica `detected` o `not_detected`. | Mantener el pedido activo. |
| `completed` | Final del plazo de una búsqueda continua. | Liberar el pedido de observación. |
| `found` | Objeto confirmado. Terminal. | Pedir parada y esperar confirmación de Navegación antes de la siguiente etapa. |
| `cancelled` | Cancelación confirmada. Terminal. | Liberar pedido y decidir otro punto, zona o tarea. |
| `timeout` | Venció el plazo finito sin confirmación. Terminal. | Detener barrido si procede; decidir reintento. No significa que el objeto no exista en la zona. |
| `error` | Problema de captura/modelo/inferencia. Terminal. | Detener barrido si procede y gestionar fallo. No equivale a objeto ausente. |
| `rejected` | Solicitud inválida, ID reutilizado o B ocupado. | Gestionar el pedido rechazado sin cancelar otro que siga activo. |

El primer `searching` lleva `reason=accepted`. El progreso puede llevar `confirming_detection` o `no_target`; informa `confirmations`, `confirmation_frames` y `confidence`. No enviar una orden de giro nueva por cada mensaje. `accepted` confirma preparación y suscripción; comprobar aparte que la cámara está publicando.

Ejemplo ilustrativo de resultado (no es evidencia de una prueba real):

```json
{"request_id":"pedido-002","class_name":"spoon","action":"search","timeout_sec":60.0,"status":"found","confirmations":3,"detection":{"class_name":"spoon","class_id":8,"confidence":0.91,"bbox":[100,120,180,220],"center":[140,170]},"frame_id":"c270_rgb","stamp":{"sec":1,"nanosec":0},"image_size":{"width":640,"height":480}}
```

El resultado describe el último fotograma de una secuencia confirmada. Caja y centro están en **píxeles**, no en metros ni en mapa. No hay profundidad ni seguimiento después de terminar. Navegación y C/Garra deben acordar aproximación y localización final; no publicar `Point` con metros inventados a partir de la caja RGB.

## 5. Confirmación temporal y tiempos

| Parámetro del nodo | Inicial | Interpretación |
|---|---|---|
| `confidence` | 0.45 | Filtro YOLO, no probabilidad garantizada de acierto. |
| `confirmation_frames` | 3 | Detecciones en fotogramas consecutivos válidos. |
| `confirmation_iou` | 0.30 | Superposición mínima de cajas para continuar una secuencia. |
| `max_confirmation_gap` | 1.0 s | Gap máximo de procesamiento y captura entre confirmaciones. |
| `request_timeout` | 0.0 s | Plazo general sin límite; sustituible por `timeout_sec` por pedido. |
| `camera_timeout` | 5.0 s | Sin imágenes nuevas válidas → `error/camera_no_frames`, incluso sin plazo de búsqueda. |

Un fotograma sin la clase, un salto de caja o un gap excesivo reinicia la confirmación. Se descartan timestamps repetidos, cero, anteriores a la aceptación, demasiado antiguos o demasiado futuros según `camera_timeout`. Las imágenes deben tener marcas nuevas del mismo reloj ROS; el publicador incluido ya lo hace. La selección por IoU evita sumar arbitrariamente cajas alejadas de la misma clase, pero no implementa tracking completo ni garantiza identidad entre objetos similares. Calibrar con la velocidad de giro y la inferencia real. `confirmation_frames=1` permite la respuesta de un solo fotograma si el experimento lo requiere.

Los parámetros del nodo se cargan al iniciar: `ros2 param set` no cambia inferencia ni tiempos cargados. Reiniciar B para modificarlos. Para variar el plazo experimental sin reiniciar, enviar `timeout_sec` en el pedido o usar `--timeout` en la demo. Un plazo ya activo no se amplía: cancelar y crear otra operación.

## 6. Duplicados, liberación y fallos

Un pedido nuevo mientras otro está activo recibe `rejected/search_busy`. Repetir exactamente el pedido activo con su mismo ID informa progreso sin reiniciar el tiempo ni las confirmaciones. Las últimas 128 operaciones aceptadas y terminadas se recuerdan en memoria: una repetición exacta reproduce el resultado; otro contenido con ese ID recibe `request_id_reused`. No es una consulta del estado visual actual. Crear un nuevo `request_id` para buscar de nuevo la misma clase. La caché no sobrevive al reinicio.

La cámara propia se libera y la suscripción a cámara compartida se elimina al terminar por éxito, plazo, cancelación, error o cierre normal del nodo. El modelo queda disponible para el siguiente pedido. El publicador frontal compartido no se cierra. El visor anotado conserva el último fotograma al terminar: consultar estados ROS y el tópico original para distinguirlo de inferencia activa.

No hay persistencia de pedidos ni recuperación distribuida automática tras caída de B o pérdida de red. El orquestador debe detectar esa situación; cuando no hay confirmación de cancelación no asumir que se liberó una operación remota. No usar un timeout local de 30 s en HRI para declarar éxito o mandar inmediatamente otra búsqueda a un B que sigue ocupado.

## 7. Conexión al flujo del robot

1. Traducir el pedido de HRI a clase válida; Navegación llega a la zona probable.
2. Enviar solicitud B y esperar `searching` del ID activo. Pedir giro una sola vez.
3. Si llega `found`, pedir parada de navegación y esperar su confirmación. La distancia/aproximación requieren el contrato del equipo.
4. Si Navegación termina el barrido sin `found`, cancelar B con el ID activo y esperar `cancelled` (o procesar el resultado terminal que haya llegado antes).
5. Decidir otro punto/zona o informar a HRI. `cancelled` solo confirma la cancelación, no que se completó un giro ni que el objeto esté ausente.
6. Cuando la aproximación esté completada, el orquestador activa C/Garra por su interfaz. B no da órdenes directas a otros equipos.

Esta secuencia está documentada para integrar; el giro, parada, aproximación y HRI real todavía no se implementaron en este workspace.

### Ejemplo si el orquestador está en Python

Agrega estos imports y los métodos siguientes a la clase del nodo existente. Llama a `init_vision_b()` desde su constructor. El paquete del orquestador debe declarar `std_msgs` como dependencia de ejecución.

```python
import json
from uuid import uuid4

from std_msgs.msg import String
```

```python
    def init_vision_b(self):
        self.pending_vision_id = None
        self.vision_requests = self.create_publisher(
            String, "/vision/search_request", 10
        )
        self.vision_results = self.create_subscription(
            String, "/vision/search_result", self.on_vision_result, 10
        )

    def request_object(self, class_name):
        if self.pending_vision_id is not None:
            self.get_logger().warning("Ya hay una búsqueda activa.")
            return False
        if self.vision_requests.get_subscription_count() == 0:
            self.get_logger().warning("El Módulo B todavía no está conectado.")
            return False

        self.pending_vision_id = uuid4().hex
        payload = {
            "request_id": self.pending_vision_id,
            "class_name": class_name.strip().lower(),
        }
        self.vision_requests.publish(String(data=json.dumps(payload)))
        return True

    def on_vision_result(self, msg):
        try:
            result = json.loads(msg.data)
            request_id = result["request_id"]
            status = result["status"]
            target = result["class_name"]
        except (ValueError, TypeError, KeyError):
            self.get_logger().warning("Respuesta de visión inválida.")
            return
        if self.pending_vision_id is None or request_id != self.pending_vision_id:
            return

        if status == "searching":
            self.get_logger().info(f"Buscando {target}.")
            # Iniciar el barrido solo la primera vez para este ID.
        elif status == "found":
            self.pending_vision_id = None
            self.get_logger().info(f"Objeto detectado: {target}.")
            # Aquí se ordena detener el barrido.
        elif status in {"error", "rejected", "cancelled", "timeout", "completed"}:
            self.pending_vision_id = None
            self.get_logger().warning(str(result.get("reason", status)))
            # Si el barrido ya estaba activo, pedir a navegación que lo detenga.
```

Desde la función que recibe a HRI, llama a `self.request_object("spoon")` después de traducir la solicitud. Las clases del modelo son `bottle`, `bowl`, `redbull`, `card`, `bag`, `pringles`, `rubik`, `fork` y `spoon`. Adapta los puntos marcados a la interfaz real de navegación. El ejemplo registra estados y no publica comandos de movimiento.

## 8. Preparar la cámara en Lyrical o Humble

Prepara el entorno de tu distribución con la guía A+B. Inicia un único publicador de cámara. En el PC de desarrollo arranca B con este bloque. En Milo sustituye `lyrical` por `humble`.

```bash
cd "$HOME/computer_vision_ws" &&
source scripts/entorno_vision.bash lyrical &&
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

Para una prueba individual en la que B abre la webcam, omite `input_topic` y usa `-p camera_index:=0`; no inicies además otro publicador de esa cámara. En la misión A+B usa captura compartida. Validación física de la actualización B y Humble pendiente; consultar [ESTADO_VALIDACION.md](ESTADO_VALIDACION.md).

## Prueba conjunta sin HRI real (AB-v0.6)

`vision_ab_demo` permite probar A→B con cámara compartida y eventos de sala/barrido introducidos a mano. Sigue [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md). Sustituye las demos individuales, no los nodos A/B. Los tópicos `/demo/vision_ab/...` son diagnóstico de esa demo: el orquestador real debe hablar directamente con los contratos de Visión y obtener llegadas/paradas/agarre de sus equipos, sin tratar un resultado visual como éxito de navegación o entrega.

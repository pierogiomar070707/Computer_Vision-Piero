# Contrato ROS del Módulo A · Versión 1

A registra y reconoce por pedido; el orquestador asigna los IDs y controla la misión. El nodo es `/person_registry`. El tipo de solicitud y respuesta es `std_msgs/msg/String`, cuyo campo `data` contiene JSON. El tópico de cámara usa `sensor_msgs/msg/Image`.

| Interfaz | Nombre por defecto | Dirección |
|---|---|---|
| Solicitudes | `/vision/person_request` | Orquestador → A |
| Respuestas | `/vision/person_result` | A → orquestador |
| Cámara compartida | `/camera/image_raw` | Cámara → A mientras hay pedido |
| Imagen anotada | `/vision/person/image_annotated` | A → visor mientras hay pedido |

Los nombres se configuran mediante `request_topic`, `result_topic`, `input_topic`, `annotated_topic`. El QoS de solicitudes/respuestas es fiable y volátil, profundidad 10. Para imágenes de entrada se usa el perfil sensor data. Inicia el receptor de resultados antes de enviar solicitudes y espera a que se descubra el suscriptor de A. No hay cola persistente de pedidos ni garantía de entrega tras reinicios.

## Solicitudes

Registro con nombre:

```json
{"request_id":"registro-001","action":"register","person_id":"invitado_1","person_name":"Piero"}
```

Registro antes de que HRI conozca el nombre:

```json
{"request_id":"registro-002","action":"register","person_id":"invitado_2"}
```

Reconocimiento de una identidad ya registrada:

```json
{"request_id":"reconocer-001","action":"recognize","person_id":"invitado_1"}
```

El nombre y el ID cumplen funciones diferentes: `person_name` es el nombre obtenido por HRI y puede repetirse; `person_id` vincula inequívocamente el registro con los pedidos de la persona dentro de la misión. En la demo, `registrar Piero` genera ese ID automáticamente y `registrar_id invitado_1 Piero` permite indicarlo a mano: son alternativas del mismo registro, no habilidades distintas. En el robot, el orquestador maneja el ID y la persona solo aporta su nombre.

### Plazo opcional por solicitud

Un orquestador o cliente experimental puede indicar `timeout_sec`, sin cambiar el arranque de A:

```json
{"request_id":"reconocer-090","action":"recognize","person_id":"invitado_1","timeout_sec":90.0}
```

El mismo campo funciona con `action=register`. Debe ser un número positivo y finito; valores inválidos reciben `rejected` con `reason=invalid_timeout_sec`. Si se omite, A utiliza su parámetro de arranque `request_timeout` (30 s por defecto). Las respuestas de operaciones aceptadas incluyen `timeout_sec` con el plazo efectivo. El cliente debe tolerar ese campo adicional.

La demo traduce `reconocer invitado_1 --timeout 90` a ese campo. La opción es para experimentación, pero cualquier orquestador puede utilizarla; no está obligado a hacerlo. El éxito puede llegar antes y la falta de imágenes sigue siendo un error independiente. El tiempo empieza al aceptar, después de cargar modelos. Una repetición del mismo pedido no reinicia el plazo. Para modificarlo durante una operación, cancela y envía un pedido nuevo con otro `request_id`.

Cancelar la operación activa usa **el mismo `request_id` de esa operación**:

```json
{"request_id":"reconocer-001","action":"cancel"}
```

`request_id` y `person_id`: texto no vacío, máximo 128 caracteres. `person_name`: texto opcional de hasta 256 caracteres. Usa un ID nuevo para cada operación. A atiende una operación a la vez. Otro pedido recibe `rejected/busy` sin cancelar el anterior. Un cancel con ID distinto recibe `rejected/no_matching_active_request`.

## Estados y resultados

Todas las respuestas incluyen `request_id`, `action`, `person_id`, `person_name` y `status`. En un cancel correcto, `action` conserva la operación original (`register`, `recognize` o `locate`). Los mensajes inválidos se rechazan; sus identificadores pueden estar vacíos si no se pudieron leer.

| Estado | Interpretación | Acción esperada del orquestador |
|---|---|---|
| `registering` | Pedido aceptado o progreso del registro. | Esperar; presentar instrucciones a la persona. |
| `registered` | Muestras guardadas correctamente. Terminal. | Habilitar la siguiente etapa de la misión. |
| `searching` | Reconocimiento aceptado o progreso. | Esperar; no asumir identidad todavía. |
| `found` | Identidad buscada confirmada en modo puntual. Terminal. | Usar ubicación visual; coordinar la entrega por las interfaces del equipo. |
| `observation` | Estado visual del modo continuo. No terminal. | Evaluar `observation_state` sin liberar el pedido. |
| `completed` | Duración del modo continuo terminada. Terminal. | Liberar pedido; no implica coincidencia. |
| `cancelled` | Operación cancelada. Terminal. | Liberar pedido y decidir qué sigue. |
| `rejected` | Pedido o registro rechazado. Terminal para ese ID, salvo cancel inválido. | Revisar `reason`; no afectar otro pedido activo. |
| `timeout` | No se completó dentro del plazo efectivo (`timeout_sec` o `request_timeout`). Terminal. | Reintentar con nuevo `request_id`, conservando `person_id`, o informar a HRI. |
| `error` | Fallo de cámara, modelo o procesamiento. Terminal. | Revisar motivo antes de continuar. |

Ejemplo de registro completo:

```json
{"request_id":"registro-001","action":"register","person_id":"invitado_1","person_name":"Piero","status":"registered","timeout_sec":30.0,"sample_count":5,"updated_existing":false}
```

Ejemplo de reconocimiento (valores ilustrativos, no evidencia de una prueba real):

```json
{"request_id":"reconocer-001","action":"recognize","person_id":"invitado_1","person_name":"Piero","status":"found","timeout_sec":30.0,"similarity":0.71,"bbox":[100,80,200,210],"center":[150,145],"image_size":{"width":640,"height":480},"frame_id":"c270_rgb","stamp":{"sec":1,"nanosec":0}}
```

`similarity` es coseno entre vectores SFace, no probabilidad de identidad. Caja y centro están en píxeles. A no entrega metros, pose en mapa ni autorización de movimiento/agarre. En modo puntual, `found` corresponde al último fotograma de una secuencia confirmada y termina el pedido. Para continuar infiriendo, utiliza el modo continuo descrito al final del contrato.

El primer mensaje de aceptación incluye `replacing_existing=true` cuando se va a actualizar un registro existente. Una respuesta terminal `registered` incluye `updated_existing=true` si reemplazó un registro, o `false` si lo creó. `person_id` se mantiene; el orquestador no debe crear otra identidad porque A vuelva a registrar. La protección contra un rostro que coincide con otro ID sigue activa; el propio ID que se actualiza se excluye de esa comprobación.

Motivos frecuentes: `no_face`, `multiple_faces`, `face_too_small`, `blurry_face`, `collecting_samples`, `confirming_match`, `target_not_matched`, `camera_no_frames`, `unknown_person_id`, `face_already_registered`, `inconsistent_face_samples`, `busy` e `invalid_timeout_sec`.

## Conservación, duplicados y límites

Los registros se guardan en `data_dir` y sobreviven al reinicio. Desde A-v0.3, `action=register` con un `person_id` existente inicia una actualización: conserva el registro anterior hasta completar y guardar las muestras nuevas, y entonces lo reemplaza atómicamente en el mismo archivo. No acumula las muestras viejas ni crea un segundo registro de ese ID. Si falla, se cancela o vence el plazo antes de guardar, el registro anterior permanece. Un nombre no vacío reemplaza el nombre anterior al completar; omitirlo o enviarlo vacío conserva el nombre existente. No hay una operación independiente de edición de nombre, borrado por ROS ni migración de `face_data` del prototipo antiguo.

Las últimas 128 operaciones terminales se recuerdan en memoria: repetir exactamente una solicitud con ese ID reproduce su respuesta; cambiar el contenido con el mismo ID se rechaza. La caché se pierde al reiniciar. No es un protocolo distribuido de ejecución exactamente una vez. Si el orquestador pierde conexión, A termina por su plazo local; al reconectar debe comprobar el estado y emitir un nuevo pedido cuando corresponda. Una actualización mediante `ros2 param set` no cambia la configuración ya cargada: reinicia A.

Las acciones `register` y `recognize` requieren **un solo rostro visible**. La nueva acción `locate` admite varios rostros para buscar un ID específico (ver la ampliación al final). Se descartan secuencias ambiguas o de baja calidad. No se implementa seguimiento de personas entre grupos, estimación de profundidad ni prueba de presencia real frente a una fotografía. Los umbrales iniciales requieren calibración con personas y cámara reales.

## Conectar HRI existente

Mantén un solo orquestador central y cierra `person_demo` durante la misión real. En la clase `Vision` de `conectores.py`, sustituye el envío de ID plano por JSON con nuevo `request_id`, `action=register` y el mismo `person_id` que HRI usa como clave de invitados. Suscríbete al resultado antes de publicar y espera `registered` con ese ID, gestionando estados terminales de error. Para reconocer, envía una operación `recognize` explícita: A no publica continuamente `/vision/persona_al_frente`.

Cambiar solo `topicos.yaml` no basta. No marques registro, búsqueda o reconocimiento como exitosos porque venció el tiempo. Tampoco ejecutes junto a visión real el simulador de HRI que publica confirmaciones sintéticas de Visión. Las operaciones de sofá y otras habilidades del reto no se implementan en este módulo.

La implementación de A es independiente de HRI: otro equipo puede usar los JSON anteriores desde cualquier nodo ROS compatible. Para la prueba física, sigue [Modulo_A_Desde_El_ZIP.md](Modulo_A_Desde_El_ZIP.md).

## Reconocimiento continuo (desde A-v0.4)

El modo puntual sigue siendo el predeterminado y conserva `found` como resultado terminal. Para mantener inferencia, añade el booleano `continuous: true` a una solicitud de reconocimiento:

```json
{"request_id":"continuo-001","action":"recognize","person_id":"invitado_1","continuous":true,"timeout_sec":90.0}
```

`continuous` solo admite booleanos; `true` se permite con `action=recognize` y es obligatorio para la nueva acción `locate`. Configuración inválida: `rejected/invalid_continuous`. Las respuestas conservan el modo en `continuous`.

Después de `searching`, publica `status=observation` con `observation_state=recognized|unconfirmed|not_visible|not_matched|ambiguous`. Estas respuestas no son terminales: no liberar el pedido ni considerar que terminó al ver una coincidencia. `recognized` incluye nombre, similitud, caja en píxeles y marca de tiempo. El resto incluye `reason` y marca de tiempo. Las coincidencias confirmadas se publican a la frecuencia de procesamiento; los estados sin coincidencia se publican al cambiar el progreso. El video anotado continúa con cada fotograma procesado.

Al alcanzar el plazo efectivo emite `completed` con `reason=duration_elapsed` y libera la suscripción. Esto no demuestra que se haya reconocido a alguien: el orquestador debe evaluar las observaciones recibidas. Un cancel con el mismo ID termina con `cancelled`; los fallos siguen terminando con `error`. Nunca publica `found` en modo continuo. El plazo no se renueva con cada coincidencia. Tratar las observaciones como evidencia del fotograma indicado, no como presencia permanente; ante finalización, error o falta de datos nuevos, dejar de usar la última observación como actual.

No se incorpora seguimiento corporal ni identificación simultánea de un grupo. La etiqueta se vuelve a confirmar tras perder la cara y no permanece sobre un rostro sin coincidencia. La cámara original continúa independientemente del ciclo de vida del pedido A.

## Prueba conjunta sin HRI real (AB-v0.6)

`vision_ab_demo` permite probar A→B con cámara compartida y eventos de sala/barrido introducidos a mano. Sigue [Integracion_A_B_Desde_El_ZIP.md](Integracion_A_B_Desde_El_ZIP.md). Sustituye las demos individuales, no los nodos A/B. Los tópicos `/demo/vision_ab/...` son diagnóstico de esa demo: el orquestador real debe hablar directamente con los contratos de Visión y obtener llegadas/paradas/agarre de sus equipos, sin tratar un resultado visual como éxito de navegación o entrega.

## Localización del destinatario (AB-v0.7)

A añade `action=locate`, siempre continuo, con `person_id` registrado y plazo positivo. Busca ese ID entre varios rostros, confirma un candidato único y publica observaciones por fotograma. Solo una observación `recognized` incluye geometría utilizable: `bbox`, `center`, `image_size`, `horizontal_offset`, `frame_id`, `stamp` y similitud. Si dos rostros coinciden con el objetivo informa `ambiguous`, sin elegir arbitrariamente.

Contrato completo, ejemplo JSON, estados, parámetros y vigencia: [Localizacion_Destinatario.md](Localizacion_Destinatario.md). Cancelación y finalización temporal conservan los estados `cancelled` y `completed`; ninguno confirma entrega. La posición es 2D y no mide distancia. El orquestador real debe solicitar giro/parada/aproximación a Navegación y recibir sus confirmaciones; nuestra demo solo publica eventos diagnósticos bajo `/demo/vision_ab/recipient_event`.

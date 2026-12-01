# Milo · Visión e integración para RoboCup@Home

En el reto, Milo recibe a un invitado, recuerda su cara y su pedido, busca el objeto y vuelve a identificar al destinatario. La **Entrega 3** reúne los equipos en un workspace ROS 2 Humble con Docker. La **Entrega 2** permite trabajar en los módulos de visión por separado.

## Instalación en un PC nuevo

| Qué quieres ejecutar | Guía de instalación |
|---|---|
| **Entrega 3 · Milo integrado** con HRI, cámara real, navegación en Gazebo y garra simulada. Una instalación para las pruebas por texto y por voz. | [Instalar la integración de Milo desde cero con Docker y ROS 2 Humble](vision_hri_nav_ws/README.md) |
| **Entrega 2 · Visión A+B** para trabajar con reconocimiento facial y detección de objetos por separado. | [Instalar A+B en ROS 2 Lyrical](computer_vision_ws/docs/instalacion_lyrical.md) · [Instalar A+B en ROS 2 Humble](computer_vision_ws/docs/instalacion_humble.md) |

## Entrega 3 · Workspace integrado de Milo

Una vez preparado el workspace, elige la prueba según cómo quieras darle el pedido a Milo.

En ambas pruebas, Nav2 mueve a Milo en Gazebo y la garra simulada envía las confirmaciones de agarre y entrega. En ninguna se recoge ni se entrega físicamente el objeto.

### Parte 1 · Interacción por texto

Un script envía por texto el nombre del invitado y su pedido para emular la conversación. La cámara real registra el rostro, detecta el objeto y reconoce al destinatario. [Abrir la guía](vision_hri_nav_ws/Prueba_Vision_HRI_Navegacion_Milo.md).

### Parte 2 · Interacción por voz

La persona responde por un micrófono real, escucha a Milo por un parlante real y muestra el rostro y el objeto a la cámara. Vosk transcribe las respuestas en inglés y Piper reproduce la voz de Milo. [Abrir la guía](vision_hri_nav_ws/Prueba_Voz_Vision_HRI_Milo.md).

### Cómo se coordina una entrega

1. HRI inicia el reto. El orquestador pide a Nav2 que lleve a Milo a la puerta y obtiene el nombre y la bebida del invitado por texto o voz.
2. Visión registra el rostro con el ID del invitado. Milo lo acompaña al sofá y recibe el pedido.
3. Nav2 lleva a Milo al lugar del objeto. Allí empieza el giro de búsqueda. Cuando Visión confirma la clase pedida, el orquestador detiene el barrido y solicita el agarre.
4. Con el agarre simulado confirmado, Milo vuelve a la sala, busca al destinatario y solicita la entrega cuando Visión confirma su identidad.

### Nodos e interfaces ROS 2 de la Entrega 3

Los nombres de las tablas corresponden a la configuración de las dos guías. La columna de entrada indica qué recibe el nodo y la de salida qué publica. Los servicios y las acciones están identificados explícitamente.

#### Visión · Ambas partes

| Nodo | Entrada | Salida |
|---|---|---|
| `/robocup_camera` (ejecutable `camera_node`) | Webcam del PC | `/camera/image_raw` alimenta los dos modelos |
| `/hri_vision_bridge` | Órdenes HRI en `/vision/registrar_persona` y `/vision/buscar_objeto`. Resultados en `/vision/person_result` y `/vision/search_result` | Solicitudes a los modelos en `/vision/person_request` y `/vision/search_request`. Confirmaciones a HRI en `/vision/persona_registrada` y `/detected_object` |
| `/person_registry` | Imagen, `/vision/person_request` y `/vision/verificar_destinatario` | `/vision/person_result`, `/vision/persona_al_frente` y video `/vision/person/image_annotated` |
| `/object_search` | Imagen y `/vision/search_request` | `/vision/search_result`, video `/detections/image_annotated` y servicio `/vision/list_classes` |
| `/milo_vision_view` (opcional) | Imagen original, ambos videos anotados y `/orquestador/estado` | Ventana con cámara, objeto y rostro. Se activa con `MILO_PREVIEW=true` |

#### HRI · Orquestador y diálogo

| Nodo | Cuándo se usa | Entradas y salidas principales |
|---|---|---|
| `/task_orchestrator_node` | Ambas partes | En la prueba por texto recibe `/orquestador/iniciar` (Bool). En la prueba por voz el servicio `/orquestador/iniciar_ronda` (SetBool) confirma si aceptó la ronda de uno o dos invitados. Publica el avance en `/orquestador/estado` (String) y coordina los pedidos y confirmaciones de Visión, Nav2 y Garra |
| `/pedido_prueba_milo` | Parte 1 | Inicia el reto y responde a `/hri/escuchar` con frases en `/hri/speech_text`. Responde a `/hri/llm/entrada` y `/hri/bert/entrada` en sus respectivos tópicos de salida |
| `/tts_node` (Piper) | Parte 2 | Recibe frases en `/hri/say`, reproduce la voz por el parlante y publica `/hri/hablando` |
| `/stt_node` (Vosk) | Parte 2 | Recibe el turno en `/hri/escuchar`, consulta `/hri/hablando` y publica la transcripción del micrófono en `/hri/speech_text` |
| `/dialogo_milo` | Parte 2 | Interpreta las frases en inglés mediante reglas. Para nombre y bebida usa `/hri/llm/entrada` → `/hri/llm/salida`. Para objeto y lugar usa `/hri/bert/entrada` → `/hri/bert/salida` |

#### Navegación · Gazebo y Nav2

| Nodo | Interfaz ROS | Función en el reto |
|---|---|---|
| `/gazebo`, `/map_server`, `/amcl` | `/clock` (reloj simulado), `/map` (mapa), `/initialpose` (entrada de AMCL), `/tf` (transformaciones) | Sitúan a Milo en el mapa de la casa |
| `/bt_navigator` | Acción `/navigate_to_pose` | Recibe la meta del orquestador y devuelve el resultado del recorrido |
| `/planner_server`, `/controller_server` | Acciones `/compute_path_to_pose` y `/follow_path` | Calculan y siguen la ruta. La comprobación previa de la Parte 2 solicita un camino hasta la puerta |
| `/behavior_server`, `/behavior_server_persona` | Acciones `/spin` y `/spin_persona` | Ejecutan los barridos en el punto de búsqueda del objeto y al volver al destinatario |

Los destinos están en [casa_lugares.yaml](vision_hri_nav_ws/src/hri/hri_orchestrator/config/casa_lugares.yaml). Las velocidades de búsqueda se ajustan en [giro_vision_milo.yaml](vision_hri_nav_ws/config/giro_vision_milo.yaml).

#### Garra · Interfaz para el equipo de manipulación

En ambas guías, `/simulador_equipos` ocupa el lugar de la garra. Para probar la implementación física, el equipo de Garra debe sustituir ese proveedor y publicar cada confirmación después de ejecutar la maniobra correspondiente. [Contrato ROS de Garra](vision_hri_nav_ws/src/hri/hri_orchestrator/config/topicos.yaml)

| Sentido | Tópico y tipo | Uso |
|---|---|---|
| Orquestador → Garra | `/garra/agarrar` (String) | Solicitar el agarre del objeto pedido |
| Garra → Orquestador | `/garra/tiene_objeto` (Bool) | Confirmar la sujeción |
| Orquestador → Garra | `/garra/entregar` (Bool) | Solicitar la entrega al destinatario |
| Garra → Orquestador | `/garra/entregado` (Bool) | Confirmar la entrega |
| Orquestador → Garra | `/garra/proceder` (Bool) | Continuar con el agarre en la etapa de la bolsa |

Para consultar el grafo de tu ejecución, pega este bloque en una terminal del PC mientras la prueba esté activa. Usa el contenedor HRI de la guía, que ya tiene configurado el dominio ROS de la simulación.

```bash
docker exec milo-hri-prueba bash -lc '
  source /opt/ros/humble/setup.bash
  ros2 node list
  ros2 topic list -t
  ros2 action list -t
  ros2 service list -t
'
```

## Entrega 2 · Visión A+B por separado

### Alcance de la demo A+B

| Componente | Estado |
|---|---|
| Personas e identidad facial | Registro por ID, reconocimiento puntual o continuo y localización del destinatario implementados |
| Objetos | Búsqueda por clase con YOLO, confirmación temporal, cancelación y plazo configurable implementados |
| Cámara frontal | Captura compartida que alimenta los módulos de personas y objetos |
| Orquestador emulado | Permite probar pedidos, asociar persona y objeto y avanzar por la misión desde una terminal |
| Conexión con HRI | Puente de mensajes incluido para integrar el orquestador del equipo |
| Postura | Prototipos disponibles en `Pose_Estimate/`. Integración en el flujo ROS de esta entrega pendiente |

El funcionamiento local de personas, objetos y localización del destinatario fue confirmado en **ROS 2 Lyrical**. Se incluyen instrucciones para **ROS 2 Humble**, cuya validación de esta entrega sigue pendiente.

### Nodos de la demo A+B

Los nombres siguientes corresponden a la configuración de la demo conjunta con cámara compartida.

| Componente | Nodo ROS | Función |
|---|---|---|
| Cámara frontal | `/robocup_camera` · ejecutable `camera_node` | Captura y publica la imagen para A y B |
| Módulo A · Personas | `/person_registry` | Registra identidades, reconoce rostros y localiza al destinatario del pedido |
| Módulo B · Objetos | `/object_search` | Busca la clase solicitada y devuelve una detección confirmada |
| Orquestador emulado | `/vision_ab_demo` | Envía pedidos a A/B y recibe sus resultados |
| Puente HRI | `/hri_vision_bridge` | Traduce los mensajes de texto de HRI al protocolo de A/B y devuelve las confirmaciones |

### Tópicos de los módulos de Visión

| Componente | Recibe | Publica |
|---|---|---|
| Cámara frontal | Cámara USB | `/camera/image_raw` |
| A · Personas | `/camera/image_raw`, `/vision/person_request` | `/vision/person_result`, `/vision/person/image_annotated` |
| B · Objetos | `/camera/image_raw`, `/vision/search_request` | `/vision/search_result`, `/detections/image_annotated` |

Las solicitudes y resultados de A/B usan `std_msgs/msg/String` con JSON y un `request_id` para asociar cada respuesta a su pedido. Las imágenes usan `sensor_msgs/msg/Image`. B también ofrece el servicio `/vision/list_classes`, de tipo `std_srvs/srv/Trigger`, que devuelve las clases del modelo.

A puede publicar la identidad confirmada al frente en `/vision/persona_al_frente` al activar `publish_person_in_front:=true`. El puente HRI recibe `/vision/registrar_persona` y `/vision/buscar_objeto`, y devuelve las confirmaciones en `/vision/persona_registrada` y `/detected_object`.

Los contratos completos, tipos y campos están en [interfaces para los equipos](computer_vision_ws/docs/integracion_equipos.md).

### Orquestador emulado

`vision_ab_demo` permite escribir comandos como `registrar_id invitado_1 Piero`, `buscar spoon --timeout 60` y `localizar_destinatario --timeout 90`. Mantiene la relación entre el invitado y su pedido, y admite una cola de pedidos para varios invitados.

La demo sigue esta secuencia.

1. Registrar a la persona y confirmar la llegada a la sala.
2. Solicitar el objeto y esperar la detección de B.
3. Confirmar el agarre y el regreso a la sala.
4. Localizar con A al destinatario original y confirmar la parada.
5. Confirmar la entrega manual cuando se atiende una cola de pedidos.

Llegada, agarre, regreso, parada y entrega se confirman manualmente desde la terminal. La demo publica su estado en `/demo/vision_ab/state`, el resultado de búsqueda asociado al invitado en `/demo/vision_ab/result` y los eventos de localización en `/demo/vision_ab/recipient_event`.

Para las pruebas individuales también se incluyen `person_demo` y `search_demo`. La prueba conjunta usa `vision_ab_demo` como único emisor de pedidos. Al integrar HRI, el orquestador central del equipo coordina la misión con los resultados de A/B.

### Objetos que detecta el modelo

El peso `best.pt` incluido detecta **9 clases de objetos**. Usa estas etiquetas exactas al solicitar una búsqueda al Módulo B.

| Etiqueta del modelo | Objeto |
|---|---|
| `bottle` | Botella |
| `bowl` | Cuenco |
| `redbull` | Lata de Red Bull |
| `card` | Tarjeta |
| `bag` | Bolsa |
| `pringles` | Envase de Pringles |
| `rubik` | Cubo de Rubik |
| `fork` | Tenedor |
| `spoon` | Cuchara |

Por ejemplo, en la demo escribe `buscar spoon --timeout 60` para buscar una cuchara.

### Instalación y pruebas de A+B

La entrega incluye el código de A y B, la cámara compartida, el orquestador emulado, el puente HRI, el peso YOLO y las guías para instalar, probar e integrar los componentes.

**Empieza en [computer_vision_ws/README.md](computer_vision_ws/README.md).**

| Plataforma | Estado de la entrega del 29 de noviembre de 2026 |
|---|---|
| Ubuntu 26.04 · ROS 2 Lyrical · Python 3.14 | Compilación y 57 pruebas automáticas correctas. Funcionamiento local de A+B y localización del destinatario confirmado por Piero |
| Ubuntu 22.04 · ROS 2 Humble · Python 3.10 | Código compartido, instalación y comandos incluidos. Validación de esta entrega en Humble pendiente |

Los modelos faciales YuNet y SFace se descargan con verificación de integridad. Consulta [modelos de la entrega](computer_vision_ws/docs/modelos.md) y [validación](computer_vision_ws/docs/validacion.md) para conocer los archivos y las pruebas realizadas.

### Para empezar

1. Elige la instalación de [Lyrical](computer_vision_ws/docs/instalacion_lyrical.md) o [Humble](computer_vision_ws/docs/instalacion_humble.md).
2. Sigue la [prueba A+B por terminales](computer_vision_ws/docs/prueba_a_b.md).
3. Consulta las [interfaces para los equipos](computer_vision_ws/docs/integracion_equipos.md) para conectar tu parte del trabajo.
4. Si utilizas una IA, pídele que lea primero [AGENTS.md](AGENTS.md) y el README del workspace. La IA necesita poder abrir los archivos del repositorio.

### Organización

| Ruta | Contenido |
|---|---|
| `computer_vision_ws/` | Entrega 2, workspace ROS 2 para integración de A y B |
| `Dataset/` | Dataset, modelos y prototipos de objetos anteriores |
| `ID_detection/` | Prototipo anterior de identificación |
| `Pose_Estimate/` | Experimentos de postura |
| `docs/README_anterior.md` | Presentación anterior del repositorio |

La entrega A+B usa el mismo código en Lyrical y Humble. Las guías por distribución contienen las diferencias de preparación. Las mejoras se preparan en ramas de trabajo y se incorporan mediante pull requests.

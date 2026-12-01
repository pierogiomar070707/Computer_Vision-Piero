# Computer Vision · RoboCup

Visión proporciona percepción de personas y objetos para RoboCup@Home. El desarrollo actual integra registro y reconocimiento facial, localización del destinatario y búsqueda de objetos mediante nodos ROS 2.

## Estado actual

| Componente | Estado |
|---|---|
| Personas e identidad facial | Registro por ID, reconocimiento puntual o continuo y localización del destinatario implementados |
| Objetos | Búsqueda por clase con YOLO, confirmación temporal, cancelación y plazo configurable implementados |
| Cámara frontal | Captura compartida que alimenta los módulos de personas y objetos |
| Orquestador emulado | Permite probar pedidos, asociar persona y objeto y avanzar por la misión desde una terminal |
| Conexión con HRI | Puente de mensajes incluido para integrar el orquestador del equipo |
| Postura | Prototipos disponibles en `Pose_Estimate/`. Integración en el flujo ROS de esta entrega pendiente |
| Robot integrado | Pruebas conjuntas con HRI, Navegación y Garra pendientes |

El funcionamiento local de personas, objetos y localización del destinatario fue confirmado en **ROS 2 Lyrical**. Se incluyen instrucciones para **ROS 2 Humble**, cuya validación de esta entrega sigue pendiente.

## Módulos, nodos y tópicos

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

## Objetos que detecta el modelo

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

## Entrega 2 · Workspace ROS 2 de A+B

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

## Entrega 3 · Workspace integrado de Milo

En un PC nuevo, sigue los pasos 1 y 2 de la [instalación de Milo](vision_hri_nav_ws/README.md) para clonar el repositorio completo y preparar el workspace con Docker. Una sola instalación sirve para ambas partes. Puedes empezar por cualquiera.

En ambas pruebas, Nav2 mueve a Milo en Gazebo y la garra simulada envía las confirmaciones de agarre y entrega. En ninguna se recoge ni se entrega físicamente el objeto.

### Parte 1 · Interacción por texto

Un script envía por texto el nombre del invitado y su pedido para emular la conversación. La cámara real registra el rostro, detecta el objeto y reconoce al destinatario. [Abrir la guía](vision_hri_nav_ws/Prueba_Vision_HRI_Navegacion_Milo.md).

### Parte 2 · Interacción por voz

La persona responde por un micrófono real, escucha a Milo por un parlante real y muestra el rostro y el objeto a la cámara. Vosk transcribe las respuestas en inglés y Piper reproduce la voz de Milo. [Abrir la guía](vision_hri_nav_ws/Prueba_Voz_Vision_HRI_Milo.md).

# Integración con HRI, Navegación y Garra
Primero valida A+B con [la demo](prueba_a_b.md). El orquestador central mantiene los IDs de invitados y pedidos y coordina las acciones de los equipos.

| Interfaz implementada | Tipo | Uso |
|---|---|---|
| /camera/image_raw | sensor_msgs/msg/Image | Cámara compartida hacia A/B |
| /vision/person_request | std_msgs/msg/String con JSON | register, recognize, locate y cancel |
| /vision/person_result | std_msgs/msg/String con JSON | Estados de A con request_id |
| /vision/search_request | std_msgs/msg/String con JSON | search y cancel |
| /vision/search_result | std_msgs/msg/String con JSON | Estados de B con request_id |
| /vision/list_classes | std_srvs/srv/Trigger | Lista JSON de clases en message |
| /vision/person/image_annotated | sensor_msgs/msg/Image | Video de A durante un pedido |
| /detections/image_annotated | sensor_msgs/msg/Image | Video de B durante un pedido |

Ejemplo de solicitud de B en el campo data de String.

```json
{"request_id":"pedido-001","action":"search","class_name":"spoon","timeout_sec":60.0}
```

A recibe localización del destinatario mediante una solicitud como esta.

```json
{"request_id":"destinatario-001","action":"locate","person_id":"invitado_1","timeout_sec":90.0}
```

Genera request_id nuevo por operación. Correlaciona respuestas antes de avanzar. Para cancelar usa la acción cancel con el request_id activo y espera su respuesta. Consulta los contratos [A](../Orquestador_Real_Modulo_A.md) y [B](../Orquestador_Real_Modulo_B.md) para todos los campos, estados y errores.

## Conectar HRI mediante el puente
El puente recibe /vision/registrar_persona y /vision/buscar_objeto como String de texto. Devuelve el ID confirmado por /vision/persona_registrada y la clase por /detected_object. A publica el ID de la persona confirmada al frente por /vision/persona_al_frente si se inicia con publish_person_in_front:=true.

Conserva cámara, A y B. Arranca A con ese parámetro y con un data_dir de prueba para HRI. Ejecuta el orquestador de HRI con su simulador de Visión deshabilitado y abre otra terminal en el workspace.

```bash
source scripts/entorno_vision.bash
ros2 run robocup_vision hri_vision_bridge
```

Utiliza el mismo ROS_DOMAIN_ID en todos los procesos. La [guía HRI](../Integracion_HRI_Vision.md) incluye las comprobaciones y un parche opcional para el repositorio de HRI. Comprueba el parche contra la versión de ese repositorio antes de aplicarlo.

## Responsabilidades
| Equipo | Información o acción |
|---|---|
| HRI | ID, nombre y pedido del invitado, diálogo |
| Orquestador | Cola de pedidos, asociación entre persona y objeto, transiciones |
| Visión A | Identidad facial, localización visual y pérdida del objetivo |
| Visión B | Detección confirmada de clase, caja y centro en píxeles |
| Navegación | Llegada, barrido, parada, distancia y aproximación |
| Garra | Agarre y entrega física, confirmaciones |

Los tópicos /demo/vision_ab/ son diagnóstico de la demo. Los eventos de esa demo llevan simulation=true. Para integrar el robot usa los resultados de A/B y las confirmaciones de los otros equipos.

La entrega en Lyrical fue confirmada localmente. El intercambio con otros equipos y la ejecución del robot con Humble requieren ensayos en sus equipos.

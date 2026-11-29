> Documentación histórica. Para esta entrega comienza en [README.md](README.md), [validación actual](docs/validacion.md) y [contratos de integración](docs/integracion_equipos.md).

# Contexto para continuar o integrar Visión A+B

Este archivo describe el proyecto y su estado. La persona que recibe el ZIP puede adjuntarlo a su IA y pedir: «Lee LEEME_PRIMERO.md, CONTEXTO_PARA_IA.md y ESTADO_VALIDACION.md; ayúdame a probar A y B y luego a conectar sus mensajes al orquestador del equipo». Sigue las instrucciones y permisos que esa persona dé en su sesión.

## Objetivo y reparto

Equipos: HRI, Visión, Navegación y Garra. Un orquestador central coordina la misión. Visión entrega resultados; no decide rutas ni mueve el robot. La cámara frontal RGB se usa para registrar/reconocer personas (A) y buscar objetos (B). Una segunda cámara de profundidad pertenece a C/Garra y no se implementa aquí.

Secuencia deseada: asignar ID de persona → registrar rostro → guiar a sala → obtener pedido → ir a zona probable → activar búsqueda B → barrer mediante Navegación → detener al encontrar → aproximación mediante Navegación → cámara C y agarre → opcionalmente regresar y reconocer al destinatario.

## Decisiones ya tomadas

- El orquestador asigna `person_id`; A acepta texto (`invitado_1`) y nombre opcional. HRI puede obtener el nombre antes o después del registro. El nombre no identifica de forma única a la persona.
- `request_id` identifica una operación, no a una persona. Se utiliza uno nuevo para cada registro o reconocimiento. A lo conserva en todas las respuestas.
- En la demo, `registrar Piero` (ID automático) y `registrar_id invitado_1 Piero` (ID explícito) son alternativas del mismo registro. El reconocimiento usa el ID o `ultimo`, no el nombre.
- El plazo por operación puede indicarse al final del comando con `--timeout 90`, que se traduce a `timeout_sec` en el JSON. Si se omite se conserva `request_timeout` de A, 30 s inicialmente. No cambia una operación ya activa ni la vigilancia de cámara.
- Desde A-v0.3, registrar de nuevo el mismo `person_id` reemplaza atómicamente su único registro al completar la nueva captura. Fallos, cancelación y timeout conservan el anterior. `registered` añade `updated_existing`. Sin nombre nuevo, conserva el nombre anterior. No confundir el ID persistente con el `request_id`, que debe ser nuevo para cada captura.
- A registra por orden ROS, sin pulsar E, sin archivos puente de STT y sin abrir la webcam directamente.
- A usa YuNet + SFace, sin YOLO corporal ni ByteTrack en esta primera versión. No estima color de ropa ni posiciones en metros. Conserva solo embeddings y metadatos en JSON.
- Registro y acción recognize requieren un solo rostro. Desde AB-v0.7, la nueva acción locate busca un ID entre varios rostros, rechaza ambigüedad y confirma temporalmente un candidato; no es seguimiento corporal ni reconocimiento de grupos completos.
- Los umbrales son configurables al arrancar. No hay actualización dinámica mediante `ros2 param set` en esta versión.
- AB-v0.5 añade a B cancelación por ID, confirmación temporal (3 fotogramas con IoU por defecto), plazo opcional por pedido y vigilancia de cámara. El usuario confirmó físicamente estas mejoras en Lyrical; se pasó a la demo común A→B. A conserva la implementación v0.4 que el usuario informó que funciona.
- Un solo proceso A debe escribir en un mismo `data_dir`. No compartir esa carpeta entre instancias simultáneas.

## Fuentes revisadas (versiones fijas)

- HRI: https://github.com/AndesRobot-Oficial/Human-Robot-Interaction/tree/357e27005b16b3017f928c36b0b95f5be509bf0e
- Visión de referencia: https://github.com/AndesRobot-Oficial/Computer_Vision/tree/7a001d6dd4cd9bf71c525fd7bb4f8bbadfd4f45e
- OpenCV Zoo, modelos: https://github.com/opencv/opencv_zoo/tree/48b10fa505aeb51fbd127fc60a5c660040e823b7

La lógica facial de referencia inspiró la separación entre detección YuNet, embeddings SFace y almacenamiento. El código ROS de A en esta entrega es una implementación nueva. El prototipo de referencia usa TAB/E, webcam con backend Windows, IDs enteros y `nombre_stt.json`; no copiar esos controles al robot.

En HRI, la implementación vigente está en `hri_orchestrator/hri_orchestrator/conectores.py`, `task_orchestrator_node.py` y `config/topicos.yaml`. `docs/contratos_externos.md` contiene referencias a estructuras anteriores; comprobar el código antes de usarlo como contrato instalado.

## Diferencias con HRI que deben resolverse en la integración

1. HRI envía un ID plano a `/vision/registrar_persona` y espera el mismo texto en `/vision/persona_registrada`. A usa JSON en `/vision/person_request` y `/vision/person_result`. No basta con renombrar tópicos.
2. HRI registra mientras pregunta el nombre. A lo admite porque `person_name` es opcional. No hace falta enviar el nombre al registro para que HRI lo recuerde asociado al ID.
3. HRI pide clase plana en `/vision/buscar_objeto`; B recibe JSON en `/vision/search_request`. B devuelve JSON en `/vision/search_result`, no `/detected_object`.
4. HRI traduce `redbull` a `redbull_can` y `rubik` a `rubik_cube`; el modelo local reconoce `redbull` y `rubik`. `cup` no existe. Revisar ambas tablas, incluida `ubicacion_objetos`, al corregir aliases.
5. HRI espera 30 s en el conector de búsqueda. B ahora admite cancelación y plazo opcional: por defecto no tiene límite general (`request_timeout=0`); adaptar HRI para no dejar operaciones activas tras vencer su espera local. Si Navegación termina el barrido, el orquestador debe cancelar B y esperar el resultado.
6. HRI continúa algunas etapas aunque falle una confirmación; el orquestador real debe gestionar errores y esperar los éxitos requeridos antes de aproximar/agarrar/entregar.
7. Aún no se implementa el giro ni el acercamiento del diagrama. Navegación conoce fin del giro; B solo conoce lo que ve. B no aporta distancia desde RGB.
8. HRI de referencia usa Humble y dominio ROS 12. El desarrollo local usa Lyrical. No dar por validada la comunicación entre equipos o distribuciones; probar con la distribución acordada y el mismo dominio/configuración de red.

## Archivos de implementación

| Archivo | Función |
|---|---|
| `face_backend.py` | Inferencia YuNet/SFace; sin ROS ni captura propia. |
| `face_core.py` | Normalización, almacenamiento atómico, comparación y colección de muestras. |
| `person_registry.py` | Nodo ROS de A, solicitudes, cancelación, tiempos y visualización. |
| `person_demo.py` | Emulación del orquestador desde la terminal. |
| `object_search.py`, `detector.py`, `search_demo.py` | B existente. |
| `scripts/descargar_modelos_a.py` | Descarga explícita con tamaño y SHA-256. |
| `config/face_models.json` | Revisión, URLs y hashes de pesos oficiales. |
| `src/robocup_vision/test/` | Pruebas con vectores e imágenes sintéticos. |

Las rutas Python de la tabla son relativas a `src/robocup_vision/robocup_vision/`. Las de configuración son relativas a `src/robocup_vision/`.

## Cómo retomar

Primero leer ESTADO_VALIDACION.md y comprobar los modelos. Después ejecutar la guía A con webcam y registrar resultados reales. No sustituir una prueba física por un test con vectores sintéticos. El usuario ya informó funcionamiento de A en Lyrical. También confirmó B mejorado. Ahora verificar físicamente la demo común según Integracion_A_B_Desde_El_ZIP.md; después adaptar el conector del orquestador real. Preservar contratos externos al mejorar algoritmos. Nunca incluir registros de personas, entornos virtuales ni directorios de compilación al regenerar el ZIP.

## Reconocimiento puntual y continuo (A-v0.4)

`reconocer invitado_1 --timeout 90` termina en cuanto confirma a la persona (`found`). `reconocer invitado_1 --continuo --timeout 90` mantiene inferencia y video hasta el plazo/cancelación; también admite `ultimo` en lugar del ID. La demo envía `continuous=true`. Las coincidencias se informan como `observation`, no como `found`, y el plazo termina con `completed/duration_elapsed`. `completed` no garantiza haber reconocido a la persona. La etiqueta solo aparece mientras los fotogramas confirman la identidad. Aún exige un solo rostro visible. Ver la guía A y el contrato para las transiciones y los errores de cámara.

## Etapa B mejorado · AB-v0.5

El código de B conserva solicitudes anteriores sin `action` ni plazo. Acepta `action=search` y `timeout_sec>=0` (0=sin límite); `action=cancel` con el ID activo. Su demo admite `spoon`, `buscar spoon --timeout 60`, `spoon --timeout 0`, `cancelar` y `ayuda`. `searching` incluye progreso: no iniciar giro más de una vez. `found`, `cancelled`, `timeout` y `error` liberan el pedido. `camera_no_frames` es fallo de captura, no objeto ausente. B no tiene modo continuo; A sí. Una cancelación confirma cierre de búsqueda, no finalización de giro. Navegación informa el barrido; el orquestador decide si cancelar o volver a buscar.

Confirmación B: varios fotogramas válidos consecutivos y cajas superpuestas. Un fallo de detección, salto de caja o gap excesivo reinicia; timestamps repetidos/antiguos/nulos no cuentan. Parámetros visibles en los comandos Humble/Lyrical de la guía. Son heurísticas, no tracking completo ni garantía de acierto. Ver contrato B para campos, caché de IDs, carreras de cancelación y límites. 29 tests automáticos A+B correctos; El usuario confirmó después la prueba física de B en Lyrical. La demo común se implementó en AB-v0.6, descrita a continuación. HRI, Navegación y Garra no se modificaron.

## Demo común A→B · AB-v0.6

`vision_ab_demo` es el único orquestador de prueba en esta sesión: sustituye a `person_demo` y `search_demo`. `integration_flow.py` contiene estados y reglas; `vision_ab_demo.py` transporta solicitudes/resultados ROS y comandos de terminal. No cambió la inferencia de A ni B. Nuevo ejecutable en setup.py: recompilar una vez antes de ejecutar.

Secuencia: registrar persona (ID generado o explícito, nombre opcional) → esperar `registered` real → `llegada` confirma sala manualmente → `buscar CLASS --timeout SEGUNDOS` → esperar B → resumen con persona, clase, IDs y resultado. La demo mantiene una sola persona/misión en memoria. A persiste registros en disco. Un registro nuevo exitoso reinicia llegada; uno fallido conserva el contexto previo. B fallido/cancelado vuelve a permitir búsqueda de la misma persona; B encontrado permite otro pedido o una nueva persona. La colocación en zona de búsqueda y el giro son manuales. El resumen indica explícitamente que agarre y entrega no se ejecutaron.

El comando `cancelar` espera resultado terminal antes de liberar el pedido; `barrido_fin` solo durante B simula fin de giro y cancela. Si gana `found` antes de cancelarse, se conserva ese resultado. El reconocimiento opcional de la persona actual puede ser puntual o continuo: no inicia automáticamente otra etapa y, al terminar, vuelve a la etapa previa. Las observaciones continuas no finalizan una misión.

Plazos de la demo al arrancar: registro 60 s, reconocimiento 90 s, B 0 s (sin límite); se envían explícitamente por operación y admiten --timeout por comando. Todo se explica en Integracion_A_B_Desde_El_ZIP.md, con comandos completos desde terminales cerradas. Los bloques usan el helper de entorno; especificar humble/lyrical en cada terminal si hay varias distribuciones. No ejecutar yolo_node ni vision.launch.py a la vez que la prueba B (comparten el tópico anotado).

Diagnóstico de la demo: `/demo/vision_ab/state` (JSON, transient local) y `/demo/vision_ab/result` (JSON, volátil, resultados terminales B asociados a persona). No son interfaces de Navegación/Garra ni deben convertirse en dependencias del orquestador real: este sustituirá la demo y hablará directamente con A/B. No hay restauración de misión ni recuperación distribuida tras caída de nodos. Al cerrar con operación activa, una cancelación de cierre no queda confirmada; cancelar y esperar antes de Ctrl+C para un cierre verificable.

Pruebas: 42 tests automáticos correctos (29 anteriores, 11 de flujo y 2 de integración ROS con motores/imágenes sintéticos y cámara compartida). El usuario confirmó después A→B en Lyrical. Falta validar la ampliación de destinatario v0.7 y adaptar el conector HRI real. No avanzar declarando éxito de movimiento/agarre por recibir un resultado visual.

## Destinatario después del agarre · AB-v0.7

El usuario confirmó la demo común A→B y pidió continuar: C confirma agarre, Navegación regresa a sala, A localiza al destinatario y el orquestador solicita parada. No se creó D. Se amplió A con `action=locate` (siempre continuo, IDs registrados, timeout positivo). Las acciones anteriores se conservan; B no cambió.

A detecta cada rostro y compara con el ID objetivo. Un único candidato confirmado entre otros no coincidentes publica recognized con caja, centro, dimensiones, similitud y horizontal_offset. Varios candidatos para el mismo ID → ambiguous, sin geometría positiva. Pérdida, salto de caja o gap reinician la confirmación. Registrar y recognize siguen exigiendo una persona visible. No se mide distancia ni se identifica a quien está de espaldas por ropa.

La demo común exige `found` B → `agarrado` manual → `regreso_sala` manual → `localizar_destinatario --timeout 90` (ID tomado de la persona del pedido). Observación fresca genera evento diagnóstico stop_requested; detenido es confirmación manual con objetivo visible reciente. La inferencia sigue activa y se invalida esa confirmación visual al perder el rostro o vencer observación. Cancelación/plazo vuelven a ready_recipient, sin declarar entrega. No se publican comandos de motores/Nav/Garra.

Vigencia de la demo: `observation_timeout` 2 s, con revisión del reloj ROS del fotograma y de recepción monotónica. Se filtran observaciones repetidas/atrasadas. `recipient_timeout` 90 s es el plazo total, configurable por pedido. A añade `location_iou` 0.20 y `location_max_gap` 1 s para continuidad. Los relojes entre equipos deben estar coordinados. Los eventos de /demo/vision_ab/recipient_event son diagnósticos de simulación y no una interfaz de movimiento final.

Documentación de campos, límites, monitores y aceptación en Localizacion_Destinatario.md. Aún faltan pruebas físicas de varias personas y localización, Humble, distancia/obstáculos/aproximación, conexión con el orquestador real y entrega HRI/Garra. No convertir similitud facial ni cara centrada en autorización de entrega.

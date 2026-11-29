> Documentación histórica. Para esta entrega comienza en [README.md](README.md), [validación actual](docs/validacion.md) y [contratos de integración](docs/integracion_equipos.md).

# Estado de validación · 27-11-2026

## Actualización de Milo en Lyrical · 29 de noviembre de 2026

- Compilación local con `colcon build --symlink-install --packages-select robocup_vision`. Los 57 tests de `src/robocup_vision/test` pasaron.
- Arranque mediante `ros2 run` de `person_registry`, `object_search` y `hri_vision_bridge`. A y B informaron que estaban listos.
- En una prueba ROS en un mismo proceso, A y B recibieron una imagen negra de 640 × 480 en `/camera/image_raw` con sus modelos reales. Ambos publicaron imagen anotada. A informó `no_face`, B informó `not_detected` para `spoon` y ambos confirmaron la cancelación. El `best.pt` del SSD cargó nueve clases.
- La sesión carecía de dispositivo `/dev/video*` y restringía los sockets UDP. La validación con webcam y el intercambio entre procesos independientes quedan pendientes para esta actualización.

## Validaciones anteriores

Entrega de desarrollo `AB-v0.7 (A-v0.5 / B-v0.1 / demo común v0.2)`. Actualizar este archivo tras cada prueba física; no sustituir evidencia pendiente por ejemplos JSON o simuladores. La tabla refleja el estado actual; las secciones de actualizaciones inferiores conservan el historial y sus pendientes de aquel momento.

| Comprobación | Estado | Alcance |
|---|---|---|
| B con webcam y demo | Confirmado por el usuario antes de A | No equivale a prueba integrada con HRI/Navegación/Garra. |
| Clases del modelo B | Comprobadas al cargar el peso local | bottle, bowl, redbull, card, bag, pringles, rubik, fork, spoon. |
| Compilación A+B en Lyrical | Correcta | Python 3.14, entorno local existente. |
| Persistencia y comparación de embeddings | 6 tests correctos | Datos sintéticos; validación de vectores, IDs, ambigüedad, muestras y archivos. |
| Mensajes ROS de A | 12 tests correctos | Nodos rclpy reales en un mismo proceso, imágenes y embeddings sintéticos. Registro, recuperación, reconocimiento, IDs, mensajes inválidos, varios rostros, ocupado, cancelación, plazos por solicitud y validación de valores inválidos. |
| Comandos de la demo | 2 tests correctos | Alternativas de registro, nombres con espacios, ID explícito, alias ultimo y plazo opcional. |
| A entre terminales del equipo local | Funcionamiento confirmado por el usuario | Las pruebas automáticas internas no prueban red entre PCs; esa validación sigue pendiente. |
| YuNet/SFace disponibles en OpenCV | Interfaces presentes | OpenCV local 4.14.0. No implica que se hayan cargado los pesos. |
| Descarga de pesos de A | Verificada localmente después de la descarga del usuario | YuNet y SFace coinciden con tamaño y SHA-256 del manifest oficial. Incluidos al regenerar el ZIP. |
| A con el usuario | Funcionamiento satisfactorio informado por el usuario en Lyrical, incluidas las ampliaciones hasta v0.4 | Falta documentar los casos detallados; no equivale a validación en Humble o robot integrado. |
| Pruebas con dos personas, desconocido y reinicio | Pendiente | Seguir pasos 6 y 7 de la guía A. |
| Humble | Pendiente | Instrucciones preparadas; no ejecutadas aquí. |
| Conector con HRI real | Pendiente | Se documentaron diferencias; no se modificó su repositorio. |
| B: cancelación, confirmación temporal y plazo opcional | Funcionamiento confirmado por el usuario en Lyrical | 9 tests ROS sintéticos correctos y comprobación física informada por el usuario antes de A→B. |
| Demo de B | 2 tests correctos | Sintaxis, plazos, cancelación y correlación del resultado terminal. |
| Demo común: reglas de flujo | 15 tests correctos | Registro antes de llegada/búsqueda, IDs, cancelación, fallos, observación continua y nuevas operaciones. |
| Demo común: transporte A→B y destinatario | 3 tests correctos | Nodos ROS reales A/B/demo, motores falsos y cámara sintética compartida; no valida webcam ni red entre PCs. |
| Demo común A→B con webcam | Confirmada por el usuario en Lyrical | No equivale a navegación/agarre/entrega reales. |
| Localización del destinatario | Implementada; prueba física pendiente | Acción locate y extensión de demo con observaciones sintéticas y eventos manuales. |
| Robot completo | Pendiente | Giro, aproximación, cámara C, agarre y entrega requieren los demás equipos. |

## Registro de la próxima verificación física

Completar al realizarla:

- Fecha/equipo/Ubuntu/ROS/cámara:
- Comprobación SHA-256 de modelos:
- Parámetros de A y `data_dir`:
- Registro persona 1, ID y resultado:
- Registro persona 2, ID y resultado:
- Reconocimiento correcto / persona desconocida / dos rostros:
- Recuperación después de reiniciar A:
- Pedido cancelado y cámara sin imágenes:
- Ejemplo JSON real y captura del gráfico, si se conservaron:
- Problemas observados y cambios necesarios:

Para declarar «registro de personas listo para integrar», debe completarse la prueba física correspondiente. Para declarar «reconocimiento listo», además debe probarse diferenciación entre personas y recuperación del registro. La demostración de B existente se mantiene separada.

## Actualización A-v0.2

Se aclararon los registros alternativos y se añadió `--timeout SEGUNDOS` en la demo, traducido al campo opcional ROS `timeout_sec`. Pasaron 12 tests automáticos en total. Reiniciar `person_demo` y `person_registry` para cargar los cambios; la cámara puede seguir abierta. Falta la comprobación física específica de esta opción nueva y la validación en Humble.

## Actualización A-v0.3

Se implementó re-registro por ID: sustituye las muestras anteriores en el mismo archivo solo tras una captura completa y guardado atómico. Se conserva el registro anterior ante cancelación, timeout, conflicto con otra identidad o fallo de disco. Se probó la actualización con el mismo rostro y con muestras nuevas, recuperación desde disco, un solo archivo por ID y conservación del nombre al omitirlo. Pasaron **16 tests automáticos** (6 de lógica/persistencia, 8 de ROS sintético y 2 de la demo). Falta la comprobación física específica del re-registro; los registros reales existentes no se modificaron durante estas pruebas. Reiniciar A y la demo para aplicar, manteniendo el mismo `data_dir`.

## Actualización A-v0.4

Se añadió reconocimiento continuo opcional, manteniendo el puntual. Se verificó con ROS y vectores sintéticos: confirmación sin terminar el pedido, pérdida del rostro y retirada de etiqueta, rostro distinto sin coincidencia, nueva confirmación al reaparecer, finalización por duración, cancelación y rechazo de modo inválido. La demo traduce `--continuo` al booleano JSON. Total: **18 tests automáticos correctos**. Prueba física de este nuevo modo pendiente del usuario. Reiniciar A y la demo; no se modificaron registros reales ni B.

## Actualización AB-v0.5 · B mejorado

B ahora acepta cancelación por ID, confirma mediante tres fotogramas consecutivos con cajas compatibles, permite `timeout_sec` por pedido (0=sin límite) y detecta falta de imágenes. La demo admite controles por terminal. Se aprobaron **29 tests automáticos A+B**: los 18 anteriores de A, 9 de B con ROS e imágenes/detecciones sintéticas y 2 de comandos de B. Casos: detección aislada, cajas que saltan, pérdidas/gaps, timestamps repetidos/antiguos/nulos, timeout y búsqueda sin límite, duplicados, cancelación/cámara propia, errores de inferencia/cámara y mensajes inválidos. No se usó webcam ni se generaron comandos de movimiento en esos tests. La fuente de A no cambió.

Próxima comprobación física: paso 8 de Modulo_B_Desde_El_ZIP.md. Confirmar éxito estable, timeout con cámara activa, búsqueda >30 s sin límite, cancelación, segundo pedido y falta de cámara. Después avanzar a demo A→B. Humble, red entre PCs y robot integrado siguen pendientes.

Comprobación adicional AB-v0.5: se cargó el peso real YOLO de B y se ejecutó una inferencia CPU sobre una imagen negra sintética, con salida válida. No es una prueba con objetos físicos. Se volvió a ejecutar la batería B (9 tests) tras ampliar el caso de plazo por pedido 0 que sustituye un plazo general finito.

## Actualización AB-v0.6 · Orquestador común de prueba

El usuario confirmó la comprobación física de B mejorado y autorizó A→B. Se añadieron `integration_flow.py` y `vision_ab_demo.py` con registro → llegada manual → búsqueda real, correlación de IDs, cancelación con espera, gestión de errores y resumen persona→objeto. Las confirmaciones de movimiento/agarre/entrega no se inventan. A/B conservan sus motores y contratos anteriores.

Compilación correcta en Lyrical y **42 tests automáticos aprobados**: 29 anteriores, 11 de estado/reglas y 2 de integración ROS usando un único publicador de cámara sintética. Incluyen registro/cámara compartida, confirmación de sala a mano, asociación correcta, cancelación por barrido, timeout y reintento, así como reconocimiento posterior. Esos tests se ejecutan en el mismo proceso, con detecciones/embeddings falsos. Pendiente: prueba física conjunta del paso 7 de la guía nueva, Humble, comunicación entre PCs y orquestador HRI real. La aplicación no escribió registros de personas reales durante las pruebas.

## Actualización AB-v0.7 · Localización del destinatario

El usuario confirmó A→B y autorizó extender el retorno al destinatario. A añade locate continuo entre varios rostros; B no se modificó. La demo amplía fases de agarre/regreso/parada manual, solicita al ID original, genera eventos diagnósticos y rechaza datos de localización atrasados o vencidos. El registro/reconocimiento anteriores mantienen sus condiciones. La inferencia no mide profundidad ni autoriza entrega.

Se aprobaron los 42 tests previos más 2 de A locate, 4 de reglas de destinatario y 1 de transporte ROS ampliado: **49 tests en total**, con imágenes/embeddings falsos. Incluyen candidato objetivo entre otros rostros, ambigüedad, caja que cambia, pérdida y recuperación, ID original, orden de confirmaciones, parada manual, caducidad y descarte de observaciones atrasadas. Prueba física específica pendiente, especialmente varias personas. Guía de aceptación: Localizacion_Destinatario.md, paso 6. No se modificaron registros reales durante las pruebas.

# Plan de integración de HRI, Visión y Navegación para Milo

Workspace de destino: `/home/piero/vision_hri_nav_ws`. El plan describe las pruebas y los cambios previstos. La simulación conjunta todavía está por ejecutar. Martha es el robot de la evidencia de Colombia. Milo es el robot del laboratorio y el objetivo de las pruebas integradas.

## 1. Inventario y fuente de cada módulo

| Módulo | Base | Evidencia y pendiente |
| --- | --- | --- |
| HRI y orquestador | [HRI main](https://github.com/AndesRobot-Oficial/Human-Robot-Interaction/tree/c140c3f5839cb25cbef75a86a493061e248d3251) | Incluye el orquestador del reto, conectores, configuración de tópicos y un simulador conjunto. Comprobar cada conector con su proveedor definitivo. |
| Evidencia de Navegación | `Navigation-MARTHA` del [ZIP de la demo](https://github.com/AndesRobot-Oficial/Human-Robot-Interaction/tree/main/evidencias/martha_bring_me), rama de referencia `busqueda-objetos` | Incluye Gazebo Classic 11, Nav2, la casa y los waypoints. El ZIP local y el publicado coinciden (SHA-256 `11f8da716a81fb55bc7dbb8984ae249d50820b4ac77b8abc6821dfcf95a79875`). |
| Navegación de Milo | [milo_ws](/home/piero/robotics_lab/projects/robocup/milo_simulation/milo_ws) | El entorno local de Milo ya trae Docker Humble, Gazebo Classic y Nav2. Usarlo para la integración. Su documentación declara `/navigate_to_pose`. Validar waypoints, huella y mapa de Milo antes de permitir movimiento físico. |
| Visión | `/home/piero/computer_vision_ws/src/robocup_vision` y su [GitHub](https://github.com/pierogiomar070707/Computer_Vision-Piero) | Registro y reconocimiento de invitados, detección de objetos y puente HRI. El registro local del 29 de noviembre documenta 57 tests aprobados en Lyrical. Humble y la ejecución conjunta están pendientes. Comparar la copia local con la publicada antes de fijar su revisión. |
| Garra | Contrato existente de HRI | Implementar un simulador independiente y documentar el contrato para el equipo de Garra. La ubicación actual del detector es 2D en píxeles. Acordar profundidad, pose, unidades y TF si la Garra física los requiere. |

La evidencia `martha_bring_me` usa `hri_fetch` con Vosk y eSpeak. Según su guía, la orden lleva a Martha a un waypoint y de vuelta a base. Los objetos del flujo documentado carecen de presencia física en Gazebo y la búsqueda opcional de Navegación usa visión simulada. Conservar ese flujo como prueba de referencia independiente.

## 2. Un orquestador y paquetes separados

Usar `hri_orchestrator/task_orchestrator_node` de HRI main como único dueño de la misión integrada. HRI interpreta y comunica. Navegación ejecuta las metas y devuelve su resultado. Visión registra, reconoce y detecta mediante su puente. Garra devuelve confirmaciones de agarre y entrega. Cargar el orquestador A→B de Visión y `fetch_node` únicamente en sus demos independientes.

Estructura propuesta:

```text
vision_hri_nav_ws/
├── src/
│   ├── hri/
│   ├── navigation/
│   ├── vision/
│   └── integration/
│       └── milo_bringup/
├── docker/
├── docs/
└── README.md
```

Mantener los nombres y las interfaces ROS de los paquetes existentes. Centralizar launch, perfiles de simulación, remapeos y parámetros compartidos en `milo_bringup`. Usar un proveedor por interfaz en cada perfil. El simulador actual de HRI cubre los tres equipos juntos, así que habrá que seleccionar sus proveedores por separado o usar un simulador de Garra independiente.

## 3. Contratos que hay que probar

- **Navegación.** `/navigate_to_pose` para Milo con `nav2_msgs/action/NavigateToPose`, marco `map` y los waypoints medidos o verificados para Milo. Verificar nombres, arranque de Nav2, TF, `/clock`, llegada, rechazo, cancelación y timeout. Mantener una fuente de waypoints compartida.
- **Visión.** Reutilizar `hri_vision_bridge` para `/vision/registrar_persona` → `/vision/persona_registrada` y `/vision/buscar_objeto` → `/detected_object`. Verificar `/vision/persona_al_frente`, clases y alias del modelo, QoS, correlación de pedidos, resultados tardíos y cancelación. Revisar quién debe producir `/vision/personas_sofa` si el reto lo requiere y qué espera HRI en `/object_position`. Elegir cámara y escena que contengan clases que el modelo reconozca, o usar un rosbag para una primera prueba reproducible. Validar por separado una cámara de simulación integrada.
- **Garra.** Probar el contrato existente de `/garra/agarrar`, `/garra/tiene_objeto`, `/garra/proceder`, `/garra/entregar` y `/garra/entregado`. Documentar tipos, secuencia, tiempos, fallos y precondiciones de cada comando. El parche existente de confirmación de entrega pasa `git apply --check` sobre el commit de HRI revisado. Probar que un invitado incorrecto o un timeout impiden la orden de entrega.

## 4. Orden de implementación y criterios de avance

| Etapa | Trabajo | Criterio para avanzar |
| --- | --- | --- |
| 1. Reproducir evidencia Humble | Correr el ZIP en Docker con nombres de proyecto, imagen y contenedor aislados. Registrar el ajuste documentado de `self.handle` a `self.goal_handle` en la copia de prueba. Unificar el dominio ROS en ambos contenedores. | Desde texto, registrar ida al waypoint y regreso a base. Comprobar cancelación y guardar comandos, versiones y logs. |
| 2. Sustituir HRI de la demo | Usar HRI main con Nav2 de Milo, Visión y Garra simuladas. Verificar primero el reto por texto y después por voz. | Un solo orquestador y un solo servidor de navegación. El estado avanza únicamente tras confirmar el resultado de Nav2. |
| 3. Conectar Visión real | Compilar `robocup_vision` desde cero dentro de Humble. Introducir A, B y el puente. Ajustar el mapeo de clases y los tiempos con una entrada reproducible. | Un pedido completa registro, navegación, detección efectiva, agarre simulado, retorno, confirmación del invitado y entrega simulada. Objeto ausente, cámara caída, cancelación o invitado incorrecto dejan un estado observable sin entrega. |
| 4. Probar Lyrical | Compilar desde fuentes con las dependencias de la distribución. Comprobar primero módulos e interfaces, después portar simulación y repetir las pruebas. | Una ejecución en Lyrical supera los mismos escenarios. Si el simulador requiere cambios adicionales, documentar la matriz de compatibilidad y conservar Humble como referencia ejecutable. |
| 5. Entregar | Convertir estas fases en un README maestro reproducible, revisar procedencia/licencias y preparar el repositorio para GitHub. | Otra persona puede instalar, lanzar, diagnosticar y sustituir el simulador por su adaptador de Garra siguiendo el README. Acordar destino y visibilidad del repositorio antes de publicar. |

## 5. Docker Humble primero, Lyrical después

Docker está disponible en el equipo. Humble en Ubuntu 22.04 permite reproducir el entorno original de HRI y de la simulación, mientras el host conserva Ubuntu 26.04 y ROS 2 Lyrical. Cada distribución tendrá sus propias dependencias Python y directorios `build`, `install` y `log`. Toda una prueba integrada debe usar una sola distribución ROS.

El riesgo principal del port es el stack de simulación de Milo, que se basa en Gazebo Classic 11. Después de identificar plugins del modelo, controladores, puente de sensores, mapas y configuración de Nav2, evaluar sus equivalentes en Lyrical. Medir esta etapa como un port desde fuentes, con validación propia.

## 6. Índice del README maestro

Seguir la estructura de `Integracion_A_B_Desde_El_ZIP.md`: requisitos, instalación desde cero, compilación, arranque por terminal o con un launch común, secuencia nominal, pruebas negativas, monitores ROS, apagado y diagnóstico. Añadir una tabla de interfaces y otra de plataformas probadas, la revisión exacta de cada fuente, la descarga de modelos y el procedimiento de Garra. Excluir entornos generados, secretos y datos biométricos del repositorio.

## 7. Actualización de voz de HRI

La copia de trabajo en `src/hri` procede del commit de HRI de la tabla y usa «Milo» en el saludo. El STT recibido coincide byte por byte con GitHub. El TTS recibido elimina un intento redundante de cargar Ryan, conserva Lessac y expone `hablar_con_piper`. Se adaptó `tts_node` a esa función en lugar de la ruta anterior de eSpeak, se añadió la dependencia de Piper y se configuró la ruta con el parámetro ROS `modelo_piper`. Mantener el modelo ONNX y su JSON en `src/hri/models/piper/` o pasar una ruta absoluta en ese parámetro.

Para preparar voz con las dependencias de HRI instaladas, ejecutar desde `src/hri`:

```bash
bash scripts/download_models.sh
```

Para una prueba de salida desde un entorno con `hri_speech` compilado y el audio disponible, ejecutar `ros2 run hri_speech tts_node` y en otra terminal publicar `ros2 topic pub --once /hri/say std_msgs/msg/String "{data: 'Hello, I am Milo.'}"`. Comprobar la salida audible y el cambio de `/hri/hablando`. Verificar el STT por separado con el micrófono de Milo antes de probar diálogo de punta a punta.

Validación local: `colcon build --packages-up-to hri_bringup` compiló los cinco paquetes de HRI en Lyrical. Una prueba ROS publicó «Hello, I am Milo.» en `/hri/say`, sintetizó muestras reales a 22 050 Hz con Lessac, capturó el audio en memoria y observó `true → false` en `/hri/hablando`. Quedan por probar la reproducción audible y la captura STT en el entorno de Milo. Para reproducción con SoundDevice, Docker ya declara PortAudio en `apt-packages.txt`. En el entorno nativo de prueba faltaba esa biblioteca.

La copia local de `milo_ws` revisada está en el commit `5da11d5`. El YAML de HRI contiene puntos adicionales y difiere del mapa local en `outdoor`. Comprobar los destinos sobre el mapa y con la huella de Milo en simulación antes de permitir movimiento físico.

La copia local de Milo apunta a [Ivan1721/milo_ws](https://github.com/Ivan1721/milo_ws). La rama [integracion](https://github.com/Ivan1721/milo_ws/tree/193078c28473f954a037cb945791d041310cf4ba) es referencia para los contratos con la base y el brazo. La rama [brazo](https://github.com/Ivan1721/milo_ws/tree/df209b1ed5e7adf51024ae44b2509b082443d403) incluye cambios de brazo real y detección de objetos. Comparar esas interfaces antes de incorporar Garra o combinar la detección con `robocup_vision`. La prueba actual sigue usando la revisión local `5da11d5` y se documenta en [Prueba_HRI_Navegacion_Milo.md](Prueba_HRI_Navegacion_Milo.md).

## Hito del 30 de noviembre de 2026

En Gazebo con Humble, el orquestador de HRI y Nav2 de Milo completaron los pedidos de los dos invitados. El script aportó texto y simuló las respuestas de LLM y BERT. Visión y Garra también estaban simuladas. Los logs confirman ambas entregas, la presentación de los invitados, la recepción de la bolsa y el cierre del reto. [Reporte](reportes/milo-20261130-222501-2NL0YJ.txt).

La próxima etapa conserva esa prueba como referencia. Primero se compila Visión en Humble y se prueba A, B y el puente con una entrada de cámara conocida. Después se desactiva únicamente Visión simulada y se repite el pedido con Nav2 de Milo y Garra simulada. El reconocimiento del destinatario y la respuesta ante una detección ausente se verifican antes del recorrido con dos invitados.

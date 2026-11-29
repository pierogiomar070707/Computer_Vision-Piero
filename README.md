# Computer Vision · RoboCup
Entrega ROS 2 de los módulos A y B para que los equipos puedan probar Visión y conectar sus componentes.

**Empieza en [computer_vision_ws/README.md](computer_vision_ws/README.md).**

| Plataforma | Estado de la entrega del 29 de noviembre de 2026 |
|---|---|
| Ubuntu 26.04 · ROS 2 Lyrical · Python 3.14 | Compilación y 57 pruebas automáticas correctas. Piero confirmó funcionamiento local de A+B y localización del destinatario. |
| Ubuntu 22.04 · ROS 2 Humble · Python 3.10 | Código compartido, instalación y comandos incluidos. Validación de esta entrega en Humble pendiente. |

El módulo A registra y reconoce rostros y localiza al destinatario de un pedido. B busca objetos con YOLO. Una cámara frontal puede alimentar ambos módulos. Se incluyen demos de terminal y un puente para HRI. Los eventos de llegada, agarre, regreso y entrega de la demo se introducen manualmente.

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

## Para empezar
1. Elige [Lyrical](computer_vision_ws/docs/instalacion_lyrical.md) o [Humble](computer_vision_ws/docs/instalacion_humble.md).
2. Sigue la [prueba A+B](computer_vision_ws/docs/prueba_a_b.md).
3. Consulta las [interfaces para los equipos](computer_vision_ws/docs/integracion_equipos.md) y la [validación](computer_vision_ws/docs/validacion.md).
4. Si utilizas una IA, pídele que lea primero [AGENTS.md](AGENTS.md) y el README del workspace. La IA necesita poder abrir los archivos del repositorio.

## Organización
| Ruta | Contenido |
|---|---|
| computer_vision_ws/ | Entrega ROS 2 para integración de A y B |
| Dataset/ | Dataset, modelos y prototipos de objetos anteriores |
| ID_detection/ | Prototipo anterior de identificación |
| Pose_Estimate/ | Experimentos de postura |
| docs/README_anterior.md | Presentación anterior del repositorio |

El código ROS se mantiene en una sola copia. Las guías por distribución contienen las diferencias de preparación. Las mejoras se preparan en ramas de trabajo y se incorporan mediante pull requests.

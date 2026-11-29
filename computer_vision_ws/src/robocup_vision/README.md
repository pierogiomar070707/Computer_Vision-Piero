# Paquete robocup_vision

Si recibiste `RoboCup_Computer_Vision_ROS2.zip`, empieza por el [README del workspace](../../README.md). Contiene la instalación desde cero, la compilación y los comandos de cámara, YOLO y visor para Lyrical y Humble. El ZIP incluye `models/best.pt`.

## Nodos y tópicos

| Nodo | Recibe | Publica |
|---|---|---|
| `camera_node` | Webcam por índice de Linux | `/camera/image_raw` · `sensor_msgs/msg/Image`, BGR8 |
| `yolo_node` | `/camera/image_raw` | `/detected_objects` · `std_msgs/msg/String` con JSON y `/detections/image_annotated` · `sensor_msgs/msg/Image` |

`launch/vision.launch.py` inicia ambos nodos y carga `config/ros_params.yaml`. Acepta `model_path` y `camera_index`. La cámara solicita 640×480 a 15 FPS. YOLO usa confianza 0.45 y tamaño de inferencia 640 por defecto. El parámetro `device` se puede fijar a `cpu` al arrancar `yolo_node` por separado.

Ejemplo del JSON del campo `data` de `/detected_objects`:

```json
{
  "frame_id": "c270_rgb",
  "stamp": {"sec": 1, "nanosec": 0},
  "detections": [
    {"class_name": "bottle", "class_id": 0, "confidence": 0.93,
     "bbox": [100, 120, 300, 420], "center": [200, 270]}
  ]
}
```

Las coordenadas están en píxeles y `bbox` tiene el orden `[x1, y1, x2, y2]`. Una lista vacía indica un fotograma procesado sin detecciones por encima del umbral.

## Archivos del paquete

- `robocup_vision/camera_node.py` captura y publica imágenes.
- `robocup_vision/yolo_node.py` publica resultados y video anotado.
- `robocup_vision/detector.py` contiene la captura e inferencia reutilizadas por los nodos y la prueba independiente.
- `models/best.pt` es el checkpoint del ZIP. Pasa su ruta absoluta al iniciar el nodo porque el modelo queda en el directorio fuente.
- `requirements.txt` instala Ultralytics y OpenCV. Usa `requirements-onnx.txt` si vas a ejecutar un modelo ONNX.

## Prueba independiente con Python

Si ya completaste la instalación del workspace, puedes reutilizar `.venv_ros` para comprobar la webcam sin iniciar los nodos. Cada bloque activa el entorno en la terminal donde lo pegues:

```bash
cd "$HOME/computer_vision_ws/src/robocup_vision" &&
source ../../.venv_ros/bin/activate &&
python -m robocup_vision.camera_test --camera 0
```

Para ejecutar YOLO en la webcam:

```bash
cd "$HOME/computer_vision_ws/src/robocup_vision" &&
source ../../.venv_ros/bin/activate &&
python -m robocup_vision.webcam \
  --model models/best.pt --camera 0 --device cpu
```

Pulsa Q para cerrar la ventana. Libera primero la cámara si los nodos ROS están abiertos. Si solo quieres el modo Python, `bash scripts/install_python.sh` crea el entorno independiente `.venv`, que usan `bash scripts/check_camera.sh` y `bash scripts/run_webcam.sh`.

El instalador `scripts/instalar.sh` del workspace está configurado para Lyrical. Para una instalación nueva desde el ZIP, usa el [procedimiento del workspace](../../README.md), que compila desde `.venv_ros`.

Para la interfaz de búsqueda bajo demanda, consulta la [guía del Módulo B desde el ZIP](../../Modulo_B_Desde_El_ZIP.md).

## B bajo demanda (AB-v0.5)

`object_search` y `search_demo` implementan el contrato actualizado de búsqueda, cancelación y plazo opcional. La confirmación por defecto requiere tres fotogramas consecutivos con cajas compatibles. Usa las guías del workspace para arrancar con parámetros explícitos y consultar los JSON; este README describe también el detector continuo `yolo_node`, que es otro ejecutable.

A usa `person_registry` y `person_demo`, con guía independiente en el workspace. B no tiene `--continuo`. Los tests de `test/` incluyen A y B con datos sintéticos; no reemplazan la prueba física.

## Demo común A→B (AB-v0.6)

`vision_ab_demo` enlaza A/B por sus contratos existentes, manteniendo persona, misión e IDs de solicitud. Se compila desde setup.py y sustituye a person_demo/search_demo durante la prueba conjunta. Véase [la guía conjunta](../../Integracion_A_B_Desde_El_ZIP.md). Las confirmaciones de llegada/barrido se introducen manualmente; no hay movimiento ni agarre.

## Localización del destinatario (AB-v0.7)

A añade action=locate y person_demo admite localizar ID --timeout 90. La demo común enlaza found de objeto, agarre/regreso manual y localización del ID original. No se crea otro módulo D ni se modifica B. Ver [Localizacion_Destinatario.md](../../Localizacion_Destinatario.md).

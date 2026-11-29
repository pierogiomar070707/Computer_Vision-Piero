"""Lógica YOLO compartida entre el ejecutable de webcam y el nodo ROS 2."""
from pathlib import Path


# Umbral de confianza por defecto para la inferencia (entre 0.0 y 1.0).
# Puedes editar este valor a mano. Un parámetro explícito tiene prioridad.
DEFAULT_CONFIDENCE = 0.45


def require_model(path):
    model_path = Path(path).expanduser().resolve()
    if not model_path.is_file():
        raise FileNotFoundError(
            f"No existe el modelo: {model_path}\n"
            "Copia tu best.pt (o best.onnx) en models/ o indica --model RUTA."
        )
    if model_path.suffix.lower() not in {".pt", ".onnx"}:
        raise ValueError("El modelo debe ser .pt o .onnx")
    return model_path


class ObjectDetector:
    def __init__(self, model_path, confidence=DEFAULT_CONFIDENCE, image_size=640, device="auto"):
        self.confidence = float(confidence)
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence debe estar entre 0.0 y 1.0")

        # Importar aquí permite comprobar la cámara sin instalar Ultralytics.
        from ultralytics import YOLO

        self.model_path = require_model(model_path)
        self.model = YOLO(str(self.model_path))
        self.image_size = int(image_size)
        self.device = str(device)

    def detect(self, frame, *, confidence=None):
        kwargs = {
            "source": frame,
            "conf": self.confidence if confidence is None else confidence,
            "imgsz": self.image_size,
            "verbose": False,
        }
        if self.device != "auto":
            kwargs["device"] = self.device
        result = self.model.predict(**kwargs)[0]
        detections = []
        if result.boxes is None:
            return detections
        for box in result.boxes:
            class_id = int(box.cls[0].item())
            name = result.names[class_id]
            x1, y1, x2, y2 = (int(round(v)) for v in box.xyxy[0].tolist())
            detections.append({
                "class_name": str(name),
                "class_id": class_id,
                "confidence": round(float(box.conf[0].item()), 4),
                "bbox": [x1, y1, x2, y2],
                "center": [round((x1 + x2) / 2), round((y1 + y2) / 2)],
            })
        return detections


def annotate_frame(frame, detections, fps=None):
    import cv2

    result = frame.copy()
    for item in detections:
        x1, y1, x2, y2 = item["bbox"]
        caption = f'{item["class_name"]} {item["confidence"]:.2f}'
        cv2.rectangle(result, (x1, y1), (x2, y2), (40, 220, 40), 2)
        cv2.putText(result, caption, (x1, max(20, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (40, 220, 40), 2)
    if fps is not None:
        cv2.putText(result, f"FPS: {fps:.1f}", (12, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)
    return result


def open_camera(source=0, width=640, height=480, fps=30):
    import cv2

    if isinstance(source, str) and source.isdigit():
        source = int(source)
    # V4L2: backend nativo de cámaras USB en Linux.
    cap = cv2.VideoCapture(source, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(
            f"No se pudo abrir la cámara {source}. "
            "Prueba --camera 1 o revisa /dev/video*. "
            "Cierra otras aplicaciones que estén usando la webcam."
        )
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))
    cap.set(cv2.CAP_PROP_FPS, int(fps))
    return cap

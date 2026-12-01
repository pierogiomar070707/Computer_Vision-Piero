"""YuNet + SFace de OpenCV Zoo. No abre cámaras ni descarga modelos al inferir."""
from pathlib import Path

import cv2

from .face_core import embedding


class FaceEngine:
    def __init__(self, model_dir, score_threshold=0.8, min_face_size=60, min_blur=30.0):
        model_dir = Path(model_dir).expanduser()
        detector = model_dir / "face_detection_yunet_2023mar.onnx"
        recognizer = model_dir / "face_recognition_sface_2021dec.onnx"
        for path in (detector, recognizer):
            if not path.is_file():
                raise FileNotFoundError(f"Falta {path}. Ejecuta scripts/descargar_modelos_a.py")
        self.detector = cv2.FaceDetectorYN.create(str(detector), "", (320, 320),
                                                float(score_threshold), 0.3, 5000)
        self.recognizer = cv2.FaceRecognizerSF.create(str(recognizer), "")
        self.min_face_size = min_face_size
        self.min_blur = min_blur

    def extract(self, frame):
        h, w = frame.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(frame)
        if faces is None:
            return []
        output = []
        for face in faces:
            x, y, width, height = [float(v) for v in face[:4]]
            x1, y1 = max(0, int(x)), max(0, int(y))
            x2, y2 = min(w, int(x + width)), min(h, int(y + height))
            item = dict(bbox=[x1, y1, x2, y2], detection_confidence=float(face[-1]),
                        embedding=None, quality="face_too_small")
            if min(x2-x1, y2-y1) >= self.min_face_size:
                gray = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2GRAY)
                blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
                item["quality"] = "blurry_face" if blur < self.min_blur else "ok"
                if item["quality"] == "ok":
                    aligned = self.recognizer.alignCrop(frame, face)
                    item["embedding"] = embedding(self.recognizer.feature(aligned))
            output.append(item)
        return output

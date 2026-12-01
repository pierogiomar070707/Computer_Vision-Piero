"""Persistencia y comparación facial, independientes de ROS y de la cámara."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

import numpy as np


def face_box_iou(first, second):
    x1, y1 = max(first[0], second[0]), max(first[1], second[1])
    x2, y2 = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0, x2-x1)*max(0, y2-y1)
    union = ((first[2]-first[0])*(first[3]-first[1]) +
             (second[2]-second[0])*(second[3]-second[1]) - intersection)
    return intersection/union if union > 0 else 0.0


def embedding(value):
    vector = np.asarray(value, dtype=np.float32).reshape(-1)
    if vector.size != 128 or not np.isfinite(vector).all():
        raise ValueError("El vector SFace debe tener 128 componentes finitas")
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm <= 0:
        raise ValueError("Vector facial de norma inválida")
    return vector / norm


class FaceStore:
    """Un registro JSON por ID; escritura atómica, sin fotos ni pickle."""

    def __init__(self, directory):
        self.directory = Path(directory).expanduser().resolve()
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.records = {}
        for path in self.directory.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if record["schema_version"] != 1 or record["model"] != "sface_2021dec":
                    raise ValueError("Formato o modelo incompatible")
                pid = record["person_id"]
                if not isinstance(pid, str) or not pid.strip() or path != self.path(pid):
                    raise ValueError("ID o nombre de archivo inválido")
                if not record["samples"]:
                    raise ValueError("Registro sin muestras")
                record["samples"] = [embedding(v) for v in record["samples"]]
                self.records[pid] = record
            except (ValueError, TypeError, KeyError, OSError) as exc:
                raise ValueError(f"Registro facial inválido: {path}: {exc}") from exc

    def path(self, person_id):
        # El ID externo nunca se usa como ruta; admite invitado_1 y nombres con Unicode.
        return self.directory / (hashlib.sha256(person_id.encode("utf-8")).hexdigest() + ".json")

    def register(self, person_id, person_name, samples):
        if not isinstance(person_id, str) or not person_id.strip():
            raise ValueError("person_id debe ser texto no vacío")
        previous = self.records.get(person_id)
        # Conservar el nombre si el orquestador registra por ID sin volver a enviarlo.
        person_name = person_name or (previous["person_name"] if previous else "")
        vectors = [embedding(v) for v in samples]
        if not vectors:
            raise ValueError("Registro sin muestras")
        record = dict(schema_version=1, model="sface_2021dec", person_id=person_id,
                      person_name=person_name, samples=[v.tolist() for v in vectors])
        fd, temporary = tempfile.mkstemp(prefix=".registro-", dir=self.directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(record, stream, ensure_ascii=False, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path(person_id))
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        record["samples"] = vectors
        self.records[person_id] = record
        return previous is not None

    def scores(self, vector):
        vector = embedding(vector)
        return {pid: max(float(np.dot(vector, sample)) for sample in record["samples"])
                for pid, record in self.records.items()}

    def match(self, vector, target, threshold, margin):
        scores = self.scores(vector)
        target_score = scores.get(target, -1.0)
        others = [score for pid, score in scores.items() if pid != target]
        accepted = target_score >= threshold and (
            not others or target_score - max(others) >= margin)
        return accepted, target_score


class EnrollmentBuffer:
    """Reúne muestras separadas en el tiempo y coherentes entre sí."""

    def __init__(self, count, interval, consistency):
        self.count, self.interval, self.consistency = count, interval, consistency
        self.reset()

    def reset(self):
        self.samples = []
        self.last_sample = float("-inf")

    def add(self, vector, now):
        vector = embedding(vector)
        if now - self.last_sample < self.interval:
            return False
        if any(float(np.dot(vector, v)) < self.consistency for v in self.samples):
            self.reset()
            raise ValueError("inconsistent_face_samples")
        self.samples.append(vector)
        self.last_sample = now
        return len(self.samples) >= self.count

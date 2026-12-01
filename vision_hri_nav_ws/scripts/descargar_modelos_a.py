#!/usr/bin/env python3
"""Descarga explícita y verificada de YuNet/SFace. No necesita ROS."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import tempfile
from urllib.request import Request, urlopen


def valid(path, spec):
    return (path.is_file() and path.stat().st_size == spec["size"]
            and hashlib.sha256(path.read_bytes()).hexdigest() == spec["sha256"])


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Solo verificar, sin red")
    parser.add_argument("--model-dir", type=Path,
                        default=root / "src/vision/robocup_vision/models")
    args = parser.parse_args()
    manifest = json.loads((root / "src/vision/robocup_vision/config/face_models.json").read_text())
    args.model_dir.mkdir(parents=True, exist_ok=True)
    for spec in manifest["models"]:
        target = args.model_dir / spec["name"]
        if valid(target, spec):
            print(f"OK: {target.name}", flush=True)
            continue
        if args.check:
            raise SystemExit(f"Falta o no coincide SHA-256: {target}")
        print(f"Descargando {target.name} ({spec['size']} bytes)…", flush=True)
        fd, tmp = tempfile.mkstemp(prefix=".modelo-", dir=args.model_dir)
        try:
            with os.fdopen(fd, "wb") as output:
                with urlopen(Request(spec["url"], headers={"User-Agent": "RoboCup-Vision"}),
                             timeout=30) as response:
                    total = 0
                    while block := response.read(1024 * 1024):
                        total += len(block)
                        if total > spec["size"]:
                            raise ValueError("La descarga supera el tamaño esperado")
                        output.write(block)
            if not valid(Path(tmp), spec):
                raise ValueError("Modelo incompleto, puntero Git LFS o SHA-256 incorrecto")
            os.replace(tmp, target)
            print(f"OK: {target.name}", flush=True)
        except Exception as exc:
            raise SystemExit(f"No se pudo descargar {target.name}: {exc}\n"
                             "Revisa Internet o descarga la URL de config/face_models.json "
                             "desde otro equipo y copia el archivo a models/.") from exc
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


if __name__ == "__main__":
    main()

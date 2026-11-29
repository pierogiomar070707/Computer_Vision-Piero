#!/usr/bin/env python3
"""ZIP portable por lista permitida; excluye datos personales y entorno local."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import zipfile


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=root.parent / "RoboCup_Vision_AB_A_v0.7.zip")
    args = parser.parse_args()
    model_tools = runpy.run_path(str(root/"scripts/descargar_modelos_a.py"))
    manifest = json.loads((root/"src/robocup_vision/config/face_models.json").read_text())
    bundled = []
    for spec in manifest["models"]:
        path = root/"src/robocup_vision/models"/spec["name"]
        if path.exists():
            if not model_tools["valid"](path, spec):
                raise SystemExit(f"No se empaqueta un modelo inválido: {path}")
            bundled.append(spec["name"])
    allowed = list(root.glob("*.md")) + [root/"HRI_Entrega_Confirmada.patch"]
    allowed += [p for p in (root/"scripts").iterdir() if p.suffix in {".py", ".bash", ".sh"}]
    package = root/"src/robocup_vision"
    allowed += [package/name for name in ("setup.py", "setup.cfg", "package.xml", ".gitignore")]
    for folder, suffixes in (("robocup_vision", {".py"}), ("test", {".py"}),
                             ("config", {".json", ".yaml"}), ("launch", {".py"}),
                             ("models", {".pt", ".onnx", ".txt"}),
                             ("scripts", {".sh"})):
        allowed += [p for p in (package/folder).glob("*") if p.suffix in suffixes]
    allowed += list(package.glob("*.txt")) + list(package.glob("*.md"))
    allowed += list((package/"resource").glob("*"))
    allowed = sorted(set(p for p in allowed if p.is_file() and not p.is_symlink()))
    metadata = dict(version="AB-v0.7", integration_demo_version="0.2", module_a_version="0.5", module_b_version="0.1", face_models_bundled=bundled,
                    physical_validation_A="user_reported_success_detailed_checks_pending",
                    physical_validation_B_update="user_reported_success_detailed_checks_pending",
                    physical_validation_AB_demo="user_reported_success_detailed_checks_pending",
                    physical_validation_recipient_location="pending", files=[])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in allowed:
            rel = path.relative_to(root).as_posix()
            data = path.read_bytes()
            archive.writestr("computer_vision_ws/"+rel, data)
            metadata["files"].append(dict(path=rel, size=len(data),
                sha256=hashlib.sha256(data).hexdigest()))
        archive.writestr("computer_vision_ws/ENTREGA_MANIFEST.json",
                         json.dumps(metadata, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(args.output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("ZIP inválido")
    print(f"OK: {args.output} | {len(allowed)} archivos | modelos A incluidos: {bundled}")


if __name__ == "__main__":
    main()

# Modelos de la entrega
| Archivo | Uso | Disponibilidad |
|---|---|---|
| best.pt | B, nueve clases de objetos | Incluido en src/robocup_vision/models/ |
| face_detection_yunet_2023mar.onnx | A, detección facial | Descarga verificada con el instalador |
| face_recognition_sface_2021dec.onnx | A, reconocimiento facial | Descarga verificada con el instalador |

SHA-256 de best.pt de esta entrega, `fde1b57d0b4d875103b39648e62e8944f3e82afd73ef1c86cb14226f22b91e46`.

Clases del peso comprobado, bottle, bowl, redbull, card, bag, pringles, rubik, fork y spoon.

Los modelos faciales proceden de OpenCV Zoo. Sus URLs, revisión, tamaños y SHA-256 están en [face_models.json](../src/robocup_vision/config/face_models.json). Las licencias YuNet y SFace acompañan el paquete. Puedes descargarlos o comprobarlos manualmente desde el workspace.

```bash
python3 scripts/descargar_modelos_a.py
python3 scripts/descargar_modelos_a.py --check
```

La inferencia utiliza archivos locales. Para operar sin Internet completa la instalación y la descarga antes de llevar el equipo al lugar de prueba.

El detector utiliza Ultralytics. Conserva sus condiciones y las licencias de OpenCV Zoo al redistribuir. El repositorio original carece de una licencia general en la raíz, y esta entrega conserva esa situación. El peso best.pt se aporta como parte del trabajo de su propietario para que los equipos reproduzcan esta entrega.

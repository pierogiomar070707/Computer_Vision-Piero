"""Webcam + YOLO en directo, sin necesidad de instalar ROS 2."""
import argparse
import time
from pathlib import Path

from .detector import ObjectDetector, annotate_frame, open_camera


def main():
    package_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Detección YOLO con Logitech C270")
    parser.add_argument("--model", default=str(package_root / "models" / "best.pt"))
    parser.add_argument("--camera", default="0", help="0, 1 o /dev/video0")
    parser.add_argument("--conf", type=float, default=0.45)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="auto", help="auto, cpu, 0 ...")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--log-interval", type=float, default=1.0,
                        help="Segundos mínimos entre mensajes para la misma escena")
    parser.add_argument("--no-display", action="store_true",
                        help="Solo terminal, sin ventana gráfica")
    args = parser.parse_args()

    import cv2

    camera = open_camera(args.camera, args.width, args.height)
    try:
        detector = ObjectDetector(args.model, args.conf, args.imgsz, args.device)
        print(f"Modelo: {detector.model_path}", flush=True)
        print(f"Cámara: {args.camera} | Confianza mínima: {args.conf}", flush=True)
        print("Detección en vivo iniciada. Presiona Q para cerrar o Ctrl+C.", flush=True)
        last_log_time = 0.0
        last_names = ()
        prior_frame_time = time.monotonic()
        while True:
            ok, frame = camera.read()
            if not ok:
                print("ERROR: la cámara dejó de entregar imágenes.", flush=True)
                break
            detections = detector.detect(frame)
            now = time.monotonic()
            names = tuple(sorted({d["class_name"] for d in detections}))
            if detections and (names != last_names or now - last_log_time >= args.log_interval):
                summary = ", ".join(
                    f'{d["class_name"]} ({d["confidence"]:.2f})' for d in detections
                )
                print(f"[YOLO] Objeto detectado: {summary}", flush=True)
                last_log_time = now
            elif not detections and last_names:
                print("[YOLO] Sin objetos detectados", flush=True)
            last_names = names
            if not args.no_display:
                elapsed = max(1e-6, now - prior_frame_time)
                view = annotate_frame(frame, detections, fps=1.0 / elapsed)
                cv2.imshow("RoboCup | Logitech C270 + YOLO", view)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            prior_frame_time = now
    except KeyboardInterrupt:
        print("Interrumpido por el usuario.", flush=True)
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

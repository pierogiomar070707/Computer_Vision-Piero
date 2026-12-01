"""Prueba RGB en directo de la webcam, SIN ROS ni modelo YOLO."""
import argparse


def main():
    parser = argparse.ArgumentParser(description="Probar webcam Logitech C270")
    parser.add_argument("--camera", default="0", help="Índice 0/1 o ruta /dev/video0")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    args = parser.parse_args()

    import cv2
    from .detector import open_camera

    camera = open_camera(args.camera, args.width, args.height)
    print(f"Cámara {args.camera} abierta. Presiona Q para cerrar.", flush=True)
    try:
        while True:
            ok, frame = camera.read()
            if not ok:
                print("No se recibió un frame de la webcam.", flush=True)
                break
            cv2.putText(frame, "Logitech C270 - Q para salir", (12, 28),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
            cv2.imshow("Prueba de camara", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

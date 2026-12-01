"""Nodo ROS 2: sensor_msgs/Image → std_msgs/String JSON con detecciones."""
import json
import time

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
from .detector import ObjectDetector, annotate_frame


class YoloNode(Node):
    def __init__(self):
        super().__init__("robocup_yolo")
        self.declare_parameter("model_path", "")
        self.declare_parameter("image_topic", "/camera/image_raw")
        self.declare_parameter("detections_topic", "/detected_objects")
        self.declare_parameter("annotated_topic", "/detections/image_annotated")
        self.declare_parameter("confidence", 0.45)
        self.declare_parameter("image_size", 640)
        self.declare_parameter("device", "auto")
        model_path = self.get_parameter("model_path").value
        if not model_path:
            raise ValueError("Falta model_path. Indica la ruta absoluta de tu best.pt o best.onnx")
        self.detector = ObjectDetector(
            model_path,
            self.get_parameter("confidence").value,
            self.get_parameter("image_size").value,
            self.get_parameter("device").value,
        )
        self.bridge = CvBridge()
        self.bridge.cvtype_to_name[16] = "8UC3"  # Compatibilidad BGR8
        image_topic = self.get_parameter("image_topic").value
        detections_topic = self.get_parameter("detections_topic").value
        annotated_topic = self.get_parameter("annotated_topic").value
        self.publisher = self.create_publisher(String, detections_topic, 10)
        self.annotated_publisher = self.create_publisher(Image, annotated_topic, 10)
        self.subscription = self.create_subscription(Image, image_topic, self.on_frame, 10)
        self.last_log = 0.0
        self.last_names = ()
        self.get_logger().info(f"Modelo {model_path} | {image_topic} → {detections_topic}")

    def on_frame(self, msg):
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
            detections = self.detector.detect(frame)
        except Exception as exc:
            self.get_logger().error(f"Error de inferencia: {exc}")
            return
        payload = {
            "frame_id": msg.header.frame_id,
            "stamp": {"sec": msg.header.stamp.sec, "nanosec": msg.header.stamp.nanosec},
            "detections": detections,
        }
        output = String()
        output.data = json.dumps(payload, ensure_ascii=False)
        self.publisher.publish(output)

        # Dibujar detecciones y publicar video anotado
        annotated = annotate_frame(frame, detections)
        annotated_msg = self.bridge.cv2_to_imgmsg(annotated, encoding="bgr8")
        annotated_msg.header = msg.header
        self.annotated_publisher.publish(annotated_msg)
        names = tuple(sorted({d["class_name"] for d in detections}))
        now = time.monotonic()
        if detections and (names != self.last_names or now - self.last_log >= 1.0):
            summary = ", ".join(
                f'{d["class_name"]} ({d["confidence"]:.2f})' for d in detections
            )
            self.get_logger().info(f"Objeto detectado: {summary}")
            self.last_log = now
        self.last_names = names


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = YoloNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()

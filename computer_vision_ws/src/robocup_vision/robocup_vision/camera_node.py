"""Nodo ROS 2: captura la Logitech C270 y publica sensor_msgs/Image."""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from .detector import open_camera


class CameraNode(Node):
    def __init__(self):
        super().__init__("robocup_camera")
        self.declare_parameter("camera_index", 0)
        self.declare_parameter("image_topic", "/camera/image_raw")
        self.declare_parameter("width", 640)
        self.declare_parameter("height", 480)
        self.declare_parameter("fps", 15)
        source = self.get_parameter("camera_index").value
        width = self.get_parameter("width").value
        height = self.get_parameter("height").value
        fps = max(1, int(self.get_parameter("fps").value))
        topic = self.get_parameter("image_topic").value
        self.camera = open_camera(source, width, height, fps)
        self.bridge = CvBridge()
        self.bridge.cvtype_to_name[16] = "8UC3"  # Compatibilidad BGR8
        self.publisher = self.create_publisher(Image, topic, 10)
        self.timer = self.create_timer(1.0 / fps, self.on_frame)
        self.get_logger().info(f"Cámara {source} → {topic}")

    def on_frame(self):
        ok, frame = self.camera.read()
        if not ok:
            self.get_logger().warning("No se pudo leer un frame de la cámara")
            return
        msg = self.bridge.cv2_to_imgmsg(frame, encoding="bgr8")
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "c270_rgb"
        self.publisher.publish(msg)

    def destroy_node(self):
        self.camera.release()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = CameraNode()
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

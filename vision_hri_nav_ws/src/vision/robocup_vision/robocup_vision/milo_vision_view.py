"""Ventana de supervisión de la cámara, los objetos y el registro facial."""
import ast
import os
import re

from cv_bridge import CvBridge
from PyQt5.QtCore import QLibraryInfo, QPoint, QRect, Qt, QTimer
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
import rclpy
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String



class VideoFrame(QWidget):
    def __init__(self):
        super().__init__()
        self.image = QImage()

    def set_image(self, image):
        self.image = image
        self.update()

    def clear(self):
        self.set_image(QImage())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)
        if not self.image.isNull():
            size = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
            origin = QPoint((self.width() - size.width()) // 2, (self.height() - size.height()) // 2)
            painter.drawImage(QRect(origin, size), self.image)


class VisionWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.videos = []
        self.setMinimumSize(600, 265)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = (self.width() - 24 - 24) // 3 - 18
        height = max(112, min(width * 3 // 4, self.height() - 112))
        for video in self.videos:
            video.setFixedHeight(height)


def main():
    rclpy.init()
    node = rclpy.create_node("milo_vision_view")
    # CvBridge importa OpenCV, que apunta por defecto a su propia instalación de Qt.
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = QLibraryInfo.location(QLibraryInfo.PluginsPath)
    if "/cv2/qt/" in os.environ.get("QT_QPA_FONTDIR", ""):
        os.environ.pop("QT_QPA_FONTDIR")
    app = QApplication([])
    window = VisionWindow()
    window.setWindowTitle("Milo · Visión")
    window.setStyleSheet("""
        VisionWindow { background: #eef1f5; }
        QFrame#visionCard { background: white; border: 1px solid #d4dce6; border-radius: 7px; }
        QLabel#visionTitle { color: #17283c; font-weight: bold; }
        QLabel#visionStatus { color: #465a72; }
    """)
    layout = QVBoxLayout(window)
    layout.setContentsMargins(12, 12, 12, 12)
    layout.addStretch()
    row = QHBoxLayout()
    row.setSpacing(12)
    layout.addLayout(row)
    layout.addStretch()
    bridge = CvBridge()
    camera = node.declare_parameter("camera_topic", "/camera/image_raw").value
    frames = {}
    labels = {}
    captions = {}
    feeds = (
        ("Cámara en vivo", camera, "Esperando video"),
        ("Detección de objetos", "/detections/image_annotated", "Esperando una búsqueda"),
        ("Registro y reconocimiento facial", "/vision/person/image_annotated", "Esperando un invitado"),
    )
    for index, (title, topic, status) in enumerate(feeds):
        card = QFrame()
        card.setObjectName("visionCard")
        panel = QVBoxLayout(card)
        panel.setContentsMargins(9, 9, 9, 9)
        panel.setSpacing(5)
        heading = QLabel(title)
        heading.setObjectName("visionTitle")
        heading.setWordWrap(True)
        heading.setFixedHeight(34)
        panel.addWidget(heading)
        captions[index] = QLabel(status)
        captions[index].setObjectName("visionStatus")
        captions[index].setWordWrap(True)
        captions[index].setFixedHeight(42)
        captions[index].setAlignment(Qt.AlignTop)
        panel.addWidget(captions[index])
        labels[index] = VideoFrame()
        panel.addWidget(labels[index])
        window.videos.append(labels[index])
        row.addWidget(card, 1)
        node.create_subscription(
            Image, topic, lambda msg, i=index: frames.update({i: msg}), qos_profile_sensor_data,
        )

    def update_status(msg):
        state = msg.data
        registered = re.fullmatch(r"(invitado_\d+) listo: (.+)", state)
        if state == "inicio del reto":
            for index in (1, 2):
                labels[index].clear()
                frames.pop(index, None)
                captions[index].setText(feeds[index][2])
        elif state.startswith("CAMARA: muestra el rostro"):
            captions[2].setText("Registro facial · " + state.removeprefix("CAMARA: "))
        elif registered:
            try:
                details = ast.literal_eval(registered[2])
            except (SyntaxError, ValueError):
                return
            if not isinstance(details, dict):
                return
            captions[2].setText(f"Registro completado · {registered[1]} · {details.get('nombre') or 'sin nombre'}")
        elif state.startswith("CAMARA: centra el rostro"):
            labels[2].clear()
            frames.pop(2, None)
            captions[2].setText("Reconocimiento para entrega · " + state.removeprefix("CAMARA: "))
        elif state.startswith("reto detenido: Vision no confirmo que "):
            captions[2].setText("Búsqueda terminada · destinatario sin confirmar")
        elif state.startswith("orden terminada para "):
            captions[2].setText("Entrega confirmada · " + state.removeprefix("orden terminada para "))
        elif state.startswith(("CAMARA: muestra el objeto", "CAMARA: muestra la bolsa", "agarrando ")):
            captions[1].setText(state.removeprefix("CAMARA: "))

    node.create_subscription(String, "/orquestador/estado", update_status, 10)

    def refresh():
        for _ in range(8):
            rclpy.spin_once(node, timeout_sec=0)
        for index, message in frames.items():
            try:
                rgb = bridge.imgmsg_to_cv2(message, "rgb8")
                height, width = rgb.shape[:2]
                image = QImage(rgb.tobytes(), width, height, width * 3, QImage.Format_RGB888)
                labels[index].set_image(image)
                if index == 0:
                    captions[index].setText(f"Video recibido · {width} × {height}")
            except Exception as exc:
                node.get_logger().warning(f"No se pudo mostrar la imagen: {exc}", throttle_duration_sec=5.0)
        frames.clear()

    window.resize(852, 314)
    window.show()
    timer = QTimer(window)
    timer.timeout.connect(refresh)
    timer.start(40)
    try:
        app.exec_()
    finally:
        timer.stop()
        node.destroy_node()
        rclpy.try_shutdown()

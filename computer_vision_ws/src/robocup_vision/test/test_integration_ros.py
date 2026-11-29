"""A y B reales por ROS con una cámara sintética compartida y motores falsos."""
import json
import tempfile
import time
from types import SimpleNamespace
import unittest

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from sensor_msgs.msg import Image
from std_msgs.msg import String

from robocup_vision.person_registry import PersonRegistry
from robocup_vision.object_search import ObjectSearch
from robocup_vision.vision_ab_demo import VisionABDemo


class IntegrationRosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.try_shutdown()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.person_faces = []
        self.objects = []
        face_engine = SimpleNamespace(extract=lambda frame: self.person_faces)
        detector = SimpleNamespace(model=SimpleNamespace(names={0:"spoon"}),
                                   detect=lambda frame: self.objects)
        self.a = PersonRegistry(engine=face_engine, parameter_overrides=[
            Parameter("data_dir", value=self.tmp.name), Parameter("sample_interval", value=.01),
            Parameter("processing_hz", value=100.)])
        self.b = ObjectSearch(detector=detector, parameter_overrides=[
            Parameter("input_topic", value="/camera/image_raw")])
        self.demo = VisionABDemo(interactive=False)
        self.camera = Node("integration_test_camera")
        self.frames = self.camera.create_publisher(Image, "/camera/image_raw", 10)
        self.summaries = []
        self.camera.create_subscription(String, "/demo/vision_ab/result",
            lambda m: self.summaries.append(json.loads(m.data)), 10)
        self.nodes = (self.a, self.b, self.demo, self.camera)
        self.spin(.3)

    def tearDown(self):
        self.demo.destroy_node()
        self.a.destroy_node()
        self.b.destroy_node()
        self.camera.destroy_node()
        self.tmp.cleanup()

    def spin(self, duration=.1):
        end = time.monotonic()+duration
        while time.monotonic() < end:
            for node in self.nodes:
                rclpy.spin_once(node, timeout_sec=.003)

    def command(self, line):
        self.demo.command(line)
        self.spin()

    def image(self):
        msg = self.a.bridge.cv2_to_imgmsg(np.zeros((240,320,3),np.uint8), "bgr8")
        msg.header.stamp = self.camera.get_clock().now().to_msg()
        msg.header.frame_id = "shared_test_camera"
        self.frames.publish(msg)
        self.spin()

    def register(self):
        vector = np.zeros(128, np.float32)
        vector[0] = 1
        self.person_faces = [dict(bbox=[10,10,100,100], quality="ok", embedding=vector,
                                 detection_confidence=.99)]
        self.command("registrar_id invitado_1 Piero --timeout 60")
        for _ in range(6):
            self.image()
        self.assertEqual(self.demo.flow.stage, "waiting_room")

    def test_camera_shared_registration_room_search_and_summary(self):
        self.register()
        self.assertIsNone(self.a.subscription)
        self.assertIsNone(self.b.subscription)
        self.command("llegada")
        self.command("buscar spoon --timeout 60")
        self.assertIsNotNone(self.b.subscription)
        self.objects = [dict(class_name="spoon", class_id=0, confidence=.9,
                             bbox=[10,40,60,100], center=[35,70])]
        for _ in range(4):
            self.image()
        self.assertEqual(self.demo.flow.stage, "completed")
        self.assertEqual(self.summaries[-1]["person"]["person_id"], "invitado_1")
        self.assertEqual(self.summaries[-1]["result"]["status"], "found")
        self.assertEqual(self.summaries[-1]["result"]["frame_id"], "shared_test_camera")
        self.assertIsNone(self.b.subscription)
        self.assertEqual(self.frames.get_subscription_count(), 0)
        self.command("reconocer actual --timeout 90")
        for _ in range(4):
            self.image()
        self.assertEqual(self.demo.flow.stage, "completed")
        self.assertIsNone(self.a.subscription)

    def test_cancel_timeout_and_retry_use_same_person_with_new_request_ids(self):
        self.register()
        self.command("llegada")
        self.command("buscar spoon --timeout 0")
        rid = self.demo.flow.pending["request"]["request_id"]
        self.command("barrido_fin")
        self.assertEqual(self.demo.flow.stage, "ready_search")
        self.assertEqual(self.summaries[-1]["result"]["status"], "cancelled")
        self.command("buscar spoon --timeout 60")
        self.assertNotEqual(self.demo.flow.pending["request"]["request_id"], rid)
        self.b.started -= 61
        self.spin(.2)
        self.assertEqual(self.demo.flow.stage, "ready_search")
        self.assertEqual(self.summaries[-1]["result"]["status"], "timeout")
        self.assertEqual(self.summaries[-1]["person"]["person_id"], "invitado_1")

    def test_recipient_location_multiple_faces_manual_stop_and_stale_guard(self):
        self.register()
        self.command("llegada")
        self.command("buscar spoon")
        self.objects = [dict(class_name="spoon", class_id=0, confidence=.9,
                             bbox=[10,40,60,100], center=[35,70])]
        for _ in range(4):
            self.image()
        self.command("agarrado")
        self.command("regreso_sala")
        target = self.person_faces[0]
        other_vector = np.zeros(128, np.float32)
        other_vector[1] = 1
        other = dict(bbox=[200,10,300,100], quality="ok", embedding=other_vector,
                     detection_confidence=.99)
        self.person_faces = [target, other]
        self.command("localizar_destinatario --timeout 90")
        for _ in range(4):
            self.image()
        self.assertEqual(self.demo.flow.stage, "recipient_visible")
        self.assertEqual(self.demo.flow.observation["face_count"], 2)
        self.assertEqual(self.demo.flow.recipient_event["kind"], "stop_requested")
        self.command("detenido")
        self.assertTrue(self.demo.flow.recipient_stop_confirmed)
        self.assertEqual(self.demo.flow.snapshot()["delivery"], "not_executed")
        self.person_faces = [other]
        self.image()
        self.assertFalse(self.demo.flow.recipient_stop_confirmed)
        self.assertEqual(self.demo.flow.recipient_event["kind"], "target_lost")
        self.person_faces = [target, other]
        for _ in range(4):
            self.image()
        self.demo.flow.recipient_observed_at -= 3
        self.spin(.3)
        self.assertEqual(self.demo.flow.observation["observation_state"], "stale")
        stale = dict(self.demo.flow.pending["request"], status="observation", observation_state="recognized",
                     stamp=dict(sec=self.camera.get_clock().now().to_msg().sec-10, nanosec=0))
        self.demo.on_result("A", String(data=json.dumps(stale)))
        with self.assertRaises(ValueError):
            self.demo.command("detenido")
        self.command("cancelar")
        self.assertEqual(self.demo.flow.stage, "ready_recipient")
        self.assertIsNone(self.a.subscription)


if __name__ == "__main__":
    unittest.main()

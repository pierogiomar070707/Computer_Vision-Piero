"""ROS real, imágenes y embeddings sintéticos: no valida reconocimiento facial real."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from sensor_msgs.msg import Image
from std_msgs.msg import String

from robocup_vision.hri_vision_bridge import HriVisionBridge
from robocup_vision.person_registry import PersonRegistry


class FakeEngine:
    def __init__(self):
        self.faces = []

    def extract(self, frame):
        return self.faces


class PersonRosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.try_shutdown()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = FakeEngine()
        self.received = []
        overrides = [Parameter("data_dir", value=self.tmp.name),
                     Parameter("sample_interval", value=.01),
                     Parameter("processing_hz", value=100.0),
                     Parameter("publish_person_in_front", value=True)]
        self.registry = PersonRegistry(engine=self.engine, parameter_overrides=overrides)
        self.peer = Node("test_person_peer")
        self.requests = self.peer.create_publisher(String, "/vision/person_request", 10)
        self.frames = self.peer.create_publisher(Image, "/camera/image_raw", 10)
        self.peer.create_subscription(String, "/vision/person_result",
            lambda msg: self.received.append(json.loads(msg.data)), 10)
        self.spin(.25)

    def tearDown(self):
        self.registry.destroy_node()
        self.peer.destroy_node()
        self.tmp.cleanup()

    def spin(self, duration=.08):
        end = time.monotonic()+duration
        while time.monotonic() < end:
            rclpy.spin_once(self.registry, timeout_sec=.005)
            rclpy.spin_once(self.peer, timeout_sec=.005)

    def send(self, **request):
        self.requests.publish(String(data=json.dumps(request)))
        self.spin()

    def image(self, timestamp_sec=None):
        msg = self.registry.bridge.cv2_to_imgmsg(np.zeros((120,160,3), dtype=np.uint8), "bgr8")
        msg.header.stamp = self.peer.get_clock().now().to_msg()
        if timestamp_sec is not None:
            msg.header.stamp.sec = timestamp_sec
        msg.header.frame_id = "test_camera"
        self.frames.publish(msg)
        self.spin()

    def face(self, index=0):
        v = np.zeros(128, dtype=np.float32)
        v[index] = 1
        return dict(bbox=[10,10,100,100], quality="ok", embedding=v,
                    detection_confidence=.99)

    def test_hri_register_and_publish_current_identity(self):
        bridge = HriVisionBridge()
        self.addCleanup(bridge.destroy_node)
        registered, visible = [], []
        requests = self.peer.create_publisher(String, "/vision/registrar_persona", 10)
        self.peer.create_subscription(String, "/vision/persona_registrada",
                                      lambda msg: registered.append(msg.data), 10)
        self.peer.create_subscription(String, "/vision/persona_al_frente",
                                      lambda msg: visible.append(msg.data), 10)
        self.spin(.25)
        requests.publish(String(data='{"person_id":"invitado_1","person_name":"Alex"}'))
        rclpy.spin_once(bridge, timeout_sec=1.0)
        self.spin()
        self.engine.faces = [self.face()]
        for _ in range(6):
            self.image()
        for _ in range(12):
            rclpy.spin_once(bridge, timeout_sec=.01)
            rclpy.spin_once(self.peer, timeout_sec=.01)
        self.assertEqual(registered, ["invitado_1"])
        self.assertEqual(self.registry.store.records["invitado_1"]["person_name"], "Alex")

        self.registry.store.register("invitado_2", "", [self.face(1)["embedding"]])
        self.engine.faces = [self.face(1)]
        for _ in range(5):
            self.image()
        self.assertGreaterEqual(len(visible), 2)
        self.assertEqual(set(visible), {"invitado_2"})
        visible.clear()
        self.engine.faces = []
        self.image()
        self.assertEqual(visible, [])
        self.engine.faces = [self.face()]
        for _ in range(5):
            self.image()
        self.assertGreaterEqual(len(visible), 2)
        self.assertEqual(set(visible), {"invitado_1"})

    def test_targeted_delivery_freezes_last_confirmed_frame(self):
        self.registry.cfg["front_on_request"] = True
        for pid, name, index in (("invitado_1", "Alex", 0), ("invitado_2", "Sam", 1)):
            self.registry.store.register(pid, name, [self.face(index)["embedding"]])
        with patch.object(self.registry, "publish_view", wraps=self.registry.publish_view) as preview:
            self.engine.faces = [self.face()]
            self.image(timestamp_sec=1)
            preview.assert_not_called()
            self.registry.on_front_request(String(data="invitado_1"))
            self.spin(.25)
            self.engine.faces = [self.face(1)]
            self.image(timestamp_sec=1)
            self.assertIn("buscando a Alex", preview.call_args.args[-1])
            self.engine.faces = [self.face()]
            for _ in range(self.registry.cfg["confirmation_frames"]):
                self.image(timestamp_sec=1)
            self.assertIn("Alex (invitado_1) | 3/3", preview.call_args.args[-1])
            count = preview.call_count
            self.image(timestamp_sec=1)
            self.assertEqual(preview.call_count, count)

    def test_hri_object_reply_requires_matching_success(self):
        bridge = HriVisionBridge()
        self.addCleanup(bridge.destroy_node)
        requests, detected = [], []
        order = self.peer.create_publisher(String, "/vision/buscar_objeto", 10)
        result = self.peer.create_publisher(String, "/vision/search_result", 10)
        self.peer.create_subscription(String, "/vision/search_request",
                                      lambda msg: requests.append(json.loads(msg.data)), 10)
        self.peer.create_subscription(String, "/detected_object",
                                      lambda msg: detected.append(msg.data), 10)
        self.spin(.25)
        order.publish(String(data="spoon"))
        rclpy.spin_once(bridge, timeout_sec=1.0)
        self.spin()
        request = requests[-1]
        self.assertEqual(request["class_name"], "spoon")
        for changes in (
            {"status": "searching"}, {"status": "found", "request_id": "old"},
            {"status": "found", "class_name": "cup"}, {"status": "found"}
        ):
            result.publish(String(data=json.dumps({**request, **changes})))
            rclpy.spin_once(bridge, timeout_sec=1.0)
            self.spin()
            self.assertEqual(detected, ["spoon"] if changes == {"status": "found"} else [])

    def test_register_reload_recognize_and_id_correlation(self):
        self.send(request_id="register-1", action="register", person_id="invitado_1", person_name="Piero")
        self.engine.faces = [self.face()]
        for _ in range(6):
            self.image()
        self.assertEqual(self.received[-1]["status"], "registered")
        self.assertEqual(self.received[-1]["request_id"], "register-1")
        from robocup_vision.face_core import FaceStore
        self.registry.store = FaceStore(self.tmp.name)
        self.send(request_id="find-1", action="recognize", person_id="invitado_1")
        self.engine.faces = [self.face(1)]
        for _ in range(3):
            self.image()
        self.assertNotEqual(self.received[-1]["status"], "found")
        self.engine.faces = [self.face()]
        for _ in range(4):
            self.image()
        self.assertEqual(self.received[-1]["status"], "found")
        self.assertEqual(self.received[-1]["request_id"], "find-1")
        self.assertEqual(self.received[-1]["person_name"], "Piero")
        self.assertEqual(self.received[-1]["frame_id"], "test_camera")
        self.send(request_id="find-1", action="recognize", person_id="invitado_1")
        self.assertEqual(self.received[-1]["status"], "found")

    def test_demo_recognizes_by_current_registered_name(self):
        from robocup_vision.integration_flow import IntegrationFlow

        store = self.registry.store
        store.register("first", "Piero", [self.face()["embedding"]])
        store.register("second", "Piero Ivan", [self.face(1)["embedding"]])
        flow = IntegrationFlow()

        for name, expected_id, face_index in (
            ("piero", "first", 0), ("Piero Ivan", "second", 1)
        ):
            _, request = flow.command(f"reconocer {name} --continuo --timeout 60")
            self.send(**request)
            self.assertEqual(self.received[-1]["person_id"], expected_id)
            self.assertTrue(flow.result("A", self.received[-1]))
            self.engine.faces = [self.face(face_index)]
            for _ in range(4):
                self.image()
            self.assertEqual(self.received[-1]["observation_state"], "recognized")
            self.assertTrue(flow.result("A", self.received[-1]))
            self.send(request_id=request["request_id"], action="cancel")
            self.assertTrue(flow.result("A", self.received[-1]))

        store.register("first", "Pedro", [self.face()["embedding"]])
        _, request = flow.command("reconocer Piero --continuo --timeout 60")
        self.send(**request)
        self.assertEqual(self.received[-1]["reason"], "unknown_person_name")
        self.assertTrue(flow.result("A", self.received[-1]))
        _, request = flow.command("reconocer Pedro --continuo --timeout 60")
        self.send(**request)
        self.assertEqual(self.received[-1]["person_id"], "first")
        self.send(request_id=request["request_id"], action="cancel")
        self.assertTrue(flow.result("A", self.received[-1]))

        store.register("first", "PIERO IVAN", [self.face()["embedding"]])
        _, request = flow.command("reconocer Piero Ivan --continuo --timeout 60")
        self.send(**request)
        self.assertEqual(self.received[-1]["reason"], "ambiguous_person_name")
        self.assertTrue(flow.result("A", self.received[-1]))

    def test_demo_recognizes_three_names_in_one_request(self):
        from robocup_vision.integration_flow import IntegrationFlow

        people = [("one", "Aleja"), ("two", "Ivan"), ("three", "Piero Ivan")]
        for index, (pid, name) in enumerate(people):
            self.registry.store.register(pid, name, [self.face(index)["embedding"]])
        flow = IntegrationFlow()
        _, request = flow.command("reconocer Aleja, Ivan, Piero Ivan --continuo --timeout 60")
        self.send(**request)
        self.assertTrue(flow.result("A", self.received[-1]))
        self.engine.faces = [self.face(0), self.face(1)]
        self.engine.faces[1]["bbox"] = [105, 10, 155, 100]
        for _ in range(4):
            self.image()
        recognized = {
            result["person_id"] for result in self.received
            if result.get("observation_state") == "recognized" and flow.result("A", result)
        }
        self.assertEqual(recognized, {"one", "two"})
        self.engine.faces = [self.face(2)]
        for _ in range(4):
            self.image()
        self.assertEqual(self.received[-1]["person_id"], "three")
        self.assertTrue(flow.result("A", self.received[-1]))
        _, cancel = flow.command("cancelar")
        self.send(**cancel)
        self.assertEqual(self.received[-1]["status"], "cancelled")
        self.assertTrue(flow.result("A", self.received[-1]))

        _, unknown = flow.command("reconocer Aleja, Otro --continuo --timeout 60")
        self.send(**unknown)
        self.assertEqual(self.received[-1]["reason"], "unknown_person_name")
        self.assertTrue(flow.result("A", self.received[-1]))

    def test_multiple_faces_busy_and_cancel(self):
        self.send(request_id="a", action="register", person_id="invitado_1")
        self.engine.faces = [self.face(), self.face(1)]
        self.image()
        self.assertEqual(self.received[-1]["reason"], "multiple_faces")
        self.assertFalse(self.registry.store.records)
        self.send(request_id="b", action="register", person_id="invitado_2")
        self.assertEqual(self.received[-1]["reason"], "busy")
        self.send(request_id="b", action="cancel")
        self.assertEqual(self.received[-1]["reason"], "no_matching_active_request")
        self.send(request_id="a", action="cancel")
        self.assertEqual(self.received[-1]["status"], "cancelled")
        self.assertIsNone(self.registry.subscription)

    def test_missing_camera_timeout_and_invalid_messages(self):
        for raw in ("[]", "null", "{bad", '{"request_id":NaN,"action":"register"}'):
            self.requests.publish(String(data=raw))
            self.spin()
            self.assertEqual(self.received[-1]["status"], "rejected")
        self.send(request_id="a", action="register", person_id="invitado_1")
        self.registry.last_frame -= 6
        self.spin(.2)
        self.assertEqual(self.received[-1]["reason"], "camera_no_frames")
        self.send(request_id="b", action="register", person_id="invitado_1")
        self.registry.started -= 31
        self.spin(.2)
        self.assertEqual(self.received[-1]["status"], "timeout")

    def test_per_request_timeout_overrides_default_without_reset_on_retry(self):
        for action in ("register", "recognize"):
            if action == "recognize":
                self.registry.store.register("invitado_1", "Piero", [self.face()["embedding"]])
            rid = "custom-" + action
            self.send(request_id=rid, action=action, person_id="invitado_1", timeout_sec=90)
            self.assertEqual(self.received[-1]["timeout_sec"], 90.0)
            started = self.registry.started
            self.send(request_id=rid, action=action, person_id="invitado_1", timeout_sec=90)
            self.assertEqual(self.registry.started, started)
            self.registry.started -= 60
            self.spin(.12)
            self.assertIsNotNone(self.registry.active)
            self.registry.started -= 31
            self.spin(.12)
            self.assertEqual(self.received[-1]["status"], "timeout")
            self.assertIsNone(self.registry.subscription)

    def test_invalid_timeout_does_not_start_request(self):
        for index, value in enumerate((0, -1, True, "60", float("nan"), float("inf"), 10**400)):
            self.send(request_id=f"invalid-{index}", action="register",
                      person_id="invitado_1", timeout_sec=value)
            self.assertEqual(self.received[-1]["reason"], "invalid_timeout_sec")
            self.assertIsNone(self.registry.active)

    def test_reregister_same_id_replaces_samples_and_keeps_one_file(self):
        self.registry.store.register("invitado_1", "Piero", [self.face()["embedding"]])
        for index in (0, 1):
            rid = f"update-{index}"
            self.send(request_id=rid, action="register", person_id="invitado_1")
            self.assertTrue(self.received[-1]["replacing_existing"])
            self.engine.faces = [self.face(index)]
            for _ in range(5):
                self.image()
            self.assertEqual(self.received[-1]["status"], "registered")
            self.assertTrue(self.received[-1]["updated_existing"])
            self.assertEqual(self.received[-1]["person_name"], "Piero")
            self.assertEqual(len(list(Path(self.tmp.name).glob("*.json"))), 1)
            from robocup_vision.face_core import FaceStore
            recovered = FaceStore(self.tmp.name)
            self.assertEqual(len(recovered.records["invitado_1"]["samples"]), 5)
            self.assertTrue(recovered.match(self.face(index)["embedding"], "invitado_1", .45, .05)[0])
            self.send(request_id=rid, action="register", person_id="invitado_1")
            self.assertTrue(self.received[-1]["updated_existing"])
            self.assertIsNone(self.registry.active)
        self.assertFalse(recovered.match(self.face(0)["embedding"], "invitado_1", .45, .05)[0])

    def test_reregister_cancel_timeout_and_storage_failure_keep_previous(self):
        self.registry.store.register("invitado_1", "Piero", [self.face()["embedding"]])
        path = self.registry.store.path("invitado_1")
        old_bytes = path.read_bytes()
        for outcome in ("cancel", "timeout", "error"):
            rid = f"rollback-{outcome}"
            self.send(request_id=rid, action="register", person_id="invitado_1", person_name="Nuevo")
            self.engine.faces = [self.face(1)]
            self.image()
            self.assertEqual(path.read_bytes(), old_bytes)
            if outcome == "cancel":
                self.send(request_id=rid, action="cancel")
                self.assertEqual(self.received[-1]["status"], "cancelled")
            elif outcome == "timeout":
                self.registry.started -= 31
                self.spin(.12)
                self.assertEqual(self.received[-1]["status"], "timeout")
            else:
                with patch("robocup_vision.face_core.os.replace", side_effect=OSError("disk failure")):
                    for _ in range(4):
                        self.image()
                self.assertEqual(self.received[-1]["status"], "error")
            self.assertEqual(path.read_bytes(), old_bytes)
            self.assertEqual(self.registry.store.records["invitado_1"]["person_name"], "Piero")
            self.assertTrue(self.registry.store.match(self.face()["embedding"], "invitado_1", .45, .05)[0])

    def test_reregister_does_not_copy_face_from_another_id(self):
        self.registry.store.register("invitado_1", "Piero", [self.face()["embedding"]])
        self.registry.store.register("invitado_2", "Otro", [self.face(1)["embedding"]])
        path = self.registry.store.path("invitado_1")
        old_bytes = path.read_bytes()
        self.send(request_id="conflicting-update", action="register", person_id="invitado_1")
        self.engine.faces = [self.face(1)]
        self.image()
        self.assertEqual(self.received[-1]["reason"], "face_already_registered")
        self.assertEqual(path.read_bytes(), old_bytes)

    def test_continuous_recognition_loss_reacquisition_and_completion(self):
        self.registry.store.register("invitado_1", "Piero", [self.face()["embedding"]])
        views = []
        original = self.registry.publish_view
        def capture(frame, header, label):
            views.append(label)
            original(frame, header, label)
        self.registry.publish_view = capture
        self.send(request_id="continuous", action="recognize", person_id="invitado_1", continuous=True)
        self.engine.faces = [self.face()]
        for _ in range(4):
            self.image()
        self.assertEqual(self.received[-1]["observation_state"], "recognized")
        self.assertEqual(self.received[-1]["status"], "observation")
        self.assertIn("Piero", views[-1])
        self.assertIsNotNone(self.registry.subscription)
        self.engine.faces = []
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "not_visible")
        self.assertNotIn("Piero", views[-1])
        self.engine.faces = [self.face(1)]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "not_matched")
        self.engine.faces = [self.face()]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "unconfirmed")
        for _ in range(3):
            self.image()
        self.assertEqual(self.received[-1]["observation_state"], "recognized")
        self.assertFalse(any(r["status"] == "found" for r in self.received))
        self.registry.started -= 31
        self.spin(.12)
        self.assertEqual(self.received[-1]["status"], "completed")
        self.assertIsNone(self.registry.subscription)

    def test_continuous_cancellation_and_invalid_mode(self):
        self.send(request_id="bad-mode", action="register", person_id="one", continuous=True)
        self.assertEqual(self.received[-1]["reason"], "invalid_continuous")
        self.registry.store.register("one", "Piero", [self.face()["embedding"]])
        self.send(request_id="cancel-mode", action="recognize", person_id="one", continuous=True)
        self.send(request_id="cancel-mode", action="cancel")
        self.assertEqual(self.received[-1]["status"], "cancelled")
        self.assertIsNone(self.registry.subscription)

    def test_locate_target_among_other_faces_and_publish_geometry(self):
        self.registry.store.register("target", "Piero", [self.face()["embedding"]])
        self.registry.store.register("other", "Otro", [self.face(1)["embedding"]])
        self.send(request_id="locate", action="locate", person_id="target", timeout_sec=90)
        target, other = self.face(), self.face(1)
        other["bbox"] = [105,10,155,100]
        self.engine.faces = [other, target]
        for _ in range(4):
            self.image()
        result = self.received[-1]
        self.assertEqual(result["observation_state"], "recognized")
        self.assertTrue(result["continuous"])
        self.assertEqual(result["face_count"], 2)
        self.assertEqual(result["target_count"], 1)
        self.assertEqual(result["center"], [55,55])
        self.assertEqual(result["image_size"], dict(width=160,height=120))
        self.assertLess(result["horizontal_offset"], 0)
        self.assertIsNotNone(self.registry.subscription)
        self.engine.faces = [other]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "not_matched")
        self.assertNotIn("bbox", self.received[-1])
        self.engine.faces = []
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "not_visible")
        self.engine.faces = [target]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "unconfirmed")
        for _ in range(3):
            self.image()
        self.assertEqual(self.received[-1]["observation_state"], "recognized")
        self.registry.started -= 91
        self.spin(.12)
        self.assertEqual(self.received[-1]["status"], "completed")

    def test_locate_ambiguity_box_jump_and_invalid_mode(self):
        self.registry.store.register("target", "Piero", [self.face()["embedding"]])
        self.send(request_id="bad-locate", action="locate", person_id="target", continuous=False)
        self.assertEqual(self.received[-1]["reason"], "invalid_continuous")
        self.send(request_id="locate", action="locate", person_id="target")
        self.engine.faces = [self.face(), self.face()]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "ambiguous")
        self.assertNotIn("center", self.received[-1])
        self.engine.faces = [self.face()]
        for _ in range(3):
            self.image()
        moved = self.face()
        moved["bbox"] = [110,10,159,100]
        self.engine.faces = [moved]
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "unconfirmed")
        self.assertNotIn("center", self.received[-1])
        self.send(request_id="locate", action="cancel")
        self.assertEqual(self.received[-1]["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()

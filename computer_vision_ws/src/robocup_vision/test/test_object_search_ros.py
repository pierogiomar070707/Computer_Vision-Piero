"""B con nodos ROS reales e imágenes/detecciones sintéticas; no usa webcam/YOLO."""
import json
from types import SimpleNamespace
import time
import unittest

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from sensor_msgs.msg import Image
from std_msgs.msg import String

from robocup_vision.object_search import ObjectSearch


class FakeDetector:
    def __init__(self):
        self.model = SimpleNamespace(names={0: "spoon", 1: "bottle"})
        self.detections = []
        self.error = None
        self.calls = 0

    def detect(self, frame, *, confidence=None):
        self.last_confidence = confidence
        self.calls += 1
        if self.error:
            raise self.error
        return self.detections


class ObjectSearchRosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        rclpy.try_shutdown()

    def setUp(self):
        self.detector = FakeDetector()
        self.received = []
        self.node = ObjectSearch(detector=self.detector, parameter_overrides=[
            Parameter("input_topic", value="/test_b/image"),
            Parameter("request_topic", value="/test_b/request"),
            Parameter("result_topic", value="/test_b/result")])
        self.peer = Node("test_object_peer")
        self.requests = self.peer.create_publisher(String, "/test_b/request", 10)
        self.frames = self.peer.create_publisher(Image, "/test_b/image", 10)
        self.peer.create_subscription(String, "/test_b/result",
            lambda m: self.received.append(json.loads(m.data)), 10)
        self.spin(.2)

    def tearDown(self):
        self.node.destroy_node()
        self.peer.destroy_node()

    def spin(self, duration=.07):
        end = time.monotonic()+duration
        while time.monotonic() < end:
            rclpy.spin_once(self.node, timeout_sec=.005)
            rclpy.spin_once(self.peer, timeout_sec=.005)

    def send(self, **request):
        self.requests.publish(String(data=json.dumps(request)))
        self.spin()

    def image(self, message=None):
        if message is None:
            message = self.node.bridge.cv2_to_imgmsg(np.zeros((240, 320, 3), np.uint8), "bgr8")
            message.header.stamp = self.peer.get_clock().now().to_msg()
            message.header.frame_id = "test_b_camera"
        self.frames.publish(message)
        self.spin()
        return message

    def box(self, x=10, label="spoon"):
        return dict(class_name=label, class_id=0, confidence=.9,
                    bbox=[x, 40, x+50, 100], center=[x+25, 70])

    def test_continuous_search_observes_after_detection_until_deadline(self):
        self.send(request_id="experiment", class_name="spoon", continuous=True,
                  timeout_sec=60, confidence=.35)
        self.detector.detections = [self.box()]
        for _ in range(3):
            self.image()
        self.assertEqual(self.detector.last_confidence, .35)
        self.assertEqual(self.received[-1]["observation_state"], "detected")
        self.assertTrue(self.node.active)
        self.detector.detections = []
        self.image()
        self.assertEqual(self.received[-1]["observation_state"], "not_detected")
        self.node.started -= 61
        self.spin()
        self.assertEqual(self.received[-1]["status"], "completed")
        self.assertIsNone(self.node.active)

    def test_single_frame_does_not_finish_and_three_consistent_frames_do(self):
        # Contrato anterior sin action/timeout sigue siendo válido.
        self.send(request_id="found", class_name="spoon")
        self.detector.detections = [self.box()]
        self.image()
        self.assertIsNotNone(self.node.active)
        self.assertEqual(self.node.confirmations, 1)
        self.image()
        self.assertNotEqual(self.received[-1]["status"], "found")
        self.image()
        result = self.received[-1]
        self.assertEqual(result["status"], "found")
        self.assertEqual(result["request_id"], "found")
        self.assertEqual(result["confirmations"], 3)
        self.assertEqual(result["frame_id"], "test_b_camera")
        self.assertEqual(result["detection"]["center"], [35, 70])
        self.assertIsNone(self.node.subscription)
        self.send(request_id="found", class_name="spoon")
        self.assertEqual(self.received[-1]["status"], "found")
        self.assertIsNone(self.node.active)

    def test_misses_box_jumps_and_gaps_reset_confirmations(self):
        self.send(request_id="reset", class_name="spoon")
        self.detector.detections = [self.box()]
        self.image()
        self.detector.detections = []
        self.image()
        self.assertEqual(self.node.confirmations, 0)
        self.detector.detections = [self.box()]
        self.image()
        self.detector.detections = [self.box(x=200)]
        self.image()
        self.assertEqual(self.node.confirmations, 1)
        self.node.last_detection -= 2
        self.image()
        self.assertEqual(self.node.confirmations, 1)
        self.node.last_detection_stamp -= 2*10**9
        self.image()
        self.assertEqual(self.node.confirmations, 1)
        self.image()
        self.image()
        self.assertEqual(self.received[-1]["status"], "found")

    def test_duplicate_stale_and_zero_timestamp_frames_are_not_counted(self):
        self.send(request_id="fresh", class_name="spoon")
        self.detector.detections = [self.box()]
        msg = self.image()
        self.image(msg)
        self.assertEqual(self.node.confirmations, 1)
        msg.header.stamp.sec -= 10
        self.image(msg)
        self.assertEqual(self.node.confirmations, 1)
        msg.header.stamp.sec = msg.header.stamp.nanosec = 0
        self.image(msg)
        self.assertEqual(self.node.confirmations, 1)

    def test_cancel_wrong_id_busy_and_new_search_after_cancel(self):
        self.send(request_id="a", class_name="spoon")
        self.send(request_id="b", action="cancel")
        self.assertEqual(self.received[-1]["reason"], "no_matching_active_request")
        self.assertEqual(self.node.active["request_id"], "a")
        self.send(request_id="b", class_name="bottle")
        self.assertEqual(self.received[-1]["reason"], "search_busy")
        self.send(request_id="a", action="cancel")
        self.assertEqual(self.received[-1]["status"], "cancelled")
        self.assertEqual(self.received[-1]["class_name"], "spoon")
        self.assertIsNone(self.node.subscription)
        self.send(request_id="c", class_name="bottle")
        self.assertEqual(self.received[-1]["status"], "searching")
        self.assertEqual(self.node.confirmations, 0)

    def test_optional_timeout_default_unlimited_and_retries_do_not_extend(self):
        self.send(request_id="unlimited", class_name="spoon")
        self.node.started -= 10000
        self.spin(.1)
        self.assertIsNotNone(self.node.active)
        self.send(request_id="unlimited", action="cancel")
        self.send(request_id="limited", class_name="spoon", timeout_sec=60)
        started = self.node.started
        self.send(request_id="limited", class_name="spoon", timeout_sec=60)
        self.assertEqual(self.node.started, started)
        self.send(request_id="limited", class_name="spoon", timeout_sec=90)
        self.assertEqual(self.received[-1]["reason"], "search_busy")
        self.node.started -= 61
        self.spin(.1)
        self.assertEqual(self.received[-1]["status"], "timeout")
        self.assertIsNone(self.node.subscription)
        self.send(request_id="limited", class_name="spoon", timeout_sec=90)
        self.assertEqual(self.received[-1]["reason"], "request_id_reused")
        self.node.cfg["request_timeout"] = 60.0
        self.send(request_id="override-default", class_name="spoon", timeout_sec=0)
        self.node.started -= 61
        self.spin(.1)
        self.assertIsNotNone(self.node.active)
        self.assertEqual(self.node.active["timeout_sec"], 0.0)

    def test_inference_over_deadline_does_not_report_found(self):
        self.send(request_id="late", class_name="spoon", timeout_sec=60)
        self.node.cfg["confirmation_frames"] = 1
        def late_inference(frame):
            self.node.started -= 61
            return [self.box()]
        self.detector.detect = late_inference
        self.image()
        self.assertEqual(self.received[-1]["status"], "timeout")

    def test_camera_and_inference_errors_release_search(self):
        self.send(request_id="camera", class_name="spoon")
        self.node.last_frame -= 6
        self.spin(.1)
        self.assertEqual(self.received[-1]["reason"], "camera_no_frames")
        self.send(request_id="engine", class_name="spoon")
        self.detector.error = ValueError("inference failure")
        self.image()
        self.assertEqual(self.received[-1]["status"], "error")
        self.assertIsNone(self.node.active)

    def test_malformed_unknown_and_invalid_timeouts_do_not_interrupt_active_search(self):
        self.send(request_id="valid", class_name="spoon")
        for raw in ("[]", "null", "bad", '{"request_id":NaN}'):
            self.requests.publish(String(data=raw))
            self.spin()
            self.assertEqual(self.received[-1]["status"], "rejected")
            self.assertEqual(self.node.active["request_id"], "valid")
        self.send(request_id="valid", action="cancel")
        for i, value in enumerate((-1, True, "60", float("nan"), float("inf"), 10**400)):
            self.send(request_id=f"bad-{i}", class_name="spoon", timeout_sec=value)
            self.assertEqual(self.received[-1]["reason"], "invalid_timeout_sec")
            self.assertIsNone(self.node.active)
        self.send(request_id="unknown", class_name="cup")
        self.assertEqual(self.received[-1]["reason"], "unknown_class")

    def test_direct_camera_is_released_on_cancel(self):
        self.node.cfg["input_topic"] = ""
        cam = SimpleNamespace(released=False)
        cam.read = lambda: (False, None)
        cam.release = lambda: setattr(cam, "released", True)
        self.node.camera_factory = lambda *args: cam
        self.send(request_id="own-camera", class_name="spoon")
        self.assertIs(self.node.camera, cam)
        self.send(request_id="own-camera", action="cancel")
        self.assertTrue(cam.released)
        self.assertIsNone(self.node.camera)


if __name__ == "__main__":
    unittest.main()

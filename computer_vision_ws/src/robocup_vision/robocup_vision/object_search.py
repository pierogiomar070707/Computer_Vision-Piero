"""B: búsqueda por pedido, confirmación temporal, cancelación y plazo opcional."""
from collections import OrderedDict
import json
import math
import time

from cv_bridge import CvBridge
import cv2
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import Header, String
from std_srvs.srv import Trigger

from .detector import DEFAULT_CONFIDENCE, ObjectDetector, annotate_frame, open_camera


def bbox_iou(first, second):
    x1, y1 = max(first[0], second[0]), max(first[1], second[1])
    x2, y2 = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0, x2-x1)*max(0, y2-y1)
    union = ((first[2]-first[0])*(first[3]-first[1]) +
             (second[2]-second[0])*(second[3]-second[1]) - intersection)
    return intersection/union if union > 0 else 0.0


class ObjectSearch(Node):
    def __init__(self, detector=None, camera_factory=open_camera, **kwargs):
        super().__init__("object_search", **kwargs)
        defaults = {
            "model_path": "", "camera_index": 0, "input_topic": "", "device": "cpu",
            "confidence": DEFAULT_CONFIDENCE, "confirmation_frames": 3,
            "confirmation_iou": 0.3, "max_confirmation_gap": 1.0,
            "request_timeout": 0.0, "camera_timeout": 5.0,
            "request_topic": "/vision/search_request", "result_topic": "/vision/search_result",
            "annotated_topic": "/detections/image_annotated",
        }
        for name, default in defaults.items():
            self.declare_parameter(name, default)
        self.cfg = {name: self.get_parameter(name).value for name in defaults}
        for name in ("confidence", "confirmation_iou"):
            if not 0 <= self.cfg[name] <= 1:
                raise ValueError(f"{name} debe estar entre 0 y 1")
        if type(self.cfg["confirmation_frames"]) is not int or self.cfg["confirmation_frames"] < 1:
            raise ValueError("confirmation_frames debe ser entero >= 1")
        for name in ("max_confirmation_gap", "camera_timeout"):
            if not 0 < self.cfg[name] < float("inf"):
                raise ValueError(f"{name} debe ser positivo y finito")
        if not 0 <= self.cfg["request_timeout"] < float("inf"):
            raise ValueError("request_timeout debe ser no negativo y finito")
        self.detector, self.camera_factory = detector, camera_factory
        self.camera = self.subscription = self.active = None
        self.completed = OrderedDict()
        self.bridge = CvBridge()
        self.bridge.cvtype_to_name[16] = "8UC3"
        self.results = self.create_publisher(String, self.cfg["result_topic"], 10)
        self.video = self.create_publisher(Image, self.cfg["annotated_topic"], 10)
        self.create_subscription(String, self.cfg["request_topic"], self.on_request, 10)
        self.create_service(Trigger, "/vision/list_classes", self.on_list_classes)
        self.timer = self.create_timer(1/15, self.tick)
        self.get_logger().info(f"B listo | confianza={self.cfg['confidence']} | "
            f"confirmaciones={self.cfg['confirmation_frames']} | "
            f"plazo={self.cfg['request_timeout']} s (0=sin límite)")

    def model_classes(self):
        if self.detector is None:
            self.detector = ObjectDetector(self.cfg["model_path"],
                confidence=self.cfg["confidence"], device=self.cfg["device"])
        names = self.detector.model.names
        return list(names.values()) if isinstance(names, dict) else list(names)

    def on_list_classes(self, request, response):
        try:
            response.message = json.dumps(sorted(self.model_classes(), key=str.casefold))
            response.success = True
        except Exception as exc:
            response.message, response.success = str(exc), False
        return response

    def report(self, request, status, **details):
        result = {key: request.get(key, "") if isinstance(request.get(key, ""), str) else ""
                  for key in ("request_id", "class_name", "action")}
        if type(request.get("timeout_sec")) is float and math.isfinite(request["timeout_sec"]):
            result["timeout_sec"] = request["timeout_sec"]
        if type(request.get("continuous")) is bool:
            result["continuous"] = request["continuous"]
        result.update(status=status, **details)
        self.results.publish(String(data=json.dumps(result, ensure_ascii=False, allow_nan=False)))
        return result

    def on_request(self, msg):
        request = {}
        try:
            request = json.loads(msg.data)
            if not isinstance(request, dict):
                request = {}
                raise ValueError("expected_json_object")
            rid, action = request.get("request_id"), request.get("action", "search")
            if not isinstance(rid, str) or not rid.strip() or len(rid) > 128:
                raise ValueError("invalid_request_id")
            if action not in ("search", "cancel"):
                raise ValueError("invalid_action")
            if action == "cancel":
                if self.active and rid == self.active["request_id"]:
                    self.finish("cancelled", reason="cancel_requested")
                else:
                    self.report(request, "rejected", reason="no_matching_active_request")
                return
            target = request.get("class_name")
            if not isinstance(target, str) or not target.strip() or len(target) > 128:
                raise ValueError("invalid_class_name")
            timeout = request.get("timeout_sec", self.cfg["request_timeout"])
            if type(timeout) not in (int, float):
                raise ValueError("invalid_timeout_sec")
            try:
                timeout = float(timeout)
            except OverflowError as exc:
                raise ValueError("invalid_timeout_sec") from exc
            if not math.isfinite(timeout) or timeout < 0:
                raise ValueError("invalid_timeout_sec")
            continuous = request.get("continuous", False)
            if type(continuous) is not bool:
                raise ValueError("invalid_continuous")
            confidence = request.get("confidence")
            if "confidence" in request and (
                type(confidence) not in (int, float) or not 0 <= confidence <= 1
            ):
                raise ValueError("invalid_confidence")
            request = dict(request_id=rid, action="search", class_name=target.strip().lower(),
                           timeout_sec=timeout, continuous=continuous)
            if confidence is not None:
                request["confidence"] = float(confidence)
            if rid in self.completed:
                original, result = self.completed[rid]
                if request == original:
                    self.results.publish(String(data=json.dumps(result, ensure_ascii=False)))
                else:
                    self.report(request, "rejected", reason="request_id_reused")
                return
            if self.active:
                if request == self.active:
                    self.progress("searching")
                else:
                    self.report(request, "rejected", reason="search_busy")
                return
            if request["class_name"] not in {name.strip().lower() for name in self.model_classes()}:
                self.report(request, "rejected", reason="unknown_class")
                return
            if not self.cfg["input_topic"]:
                self.camera = self.camera_factory(self.cfg["camera_index"], 640, 480, 15)
            self.active = request
            self.started = self.last_frame = time.monotonic()
            self.start_ros_ns = self.get_clock().now().nanoseconds
            self.last_stamp = None
            self.candidate = None
            self.confirmations = 0
            self.last_detection = None
            self.last_detection_stamp = None
            self.last_progress = None
            if self.cfg["input_topic"]:
                self.subscription = self.create_subscription(
                    Image, self.cfg["input_topic"], self.on_image, qos_profile_sensor_data)
            self.progress("accepted")
            self.get_logger().info(f"{rid}: buscar {request['class_name']} | plazo {timeout:g} s (0=sin límite)")
        except ValueError as exc:
            if self.active is request:
                self.finish("error", reason=str(exc))
            else:
                self.report(request if isinstance(request, dict) else {}, "rejected", reason=str(exc))
        except Exception as exc:
            if self.active:
                self.finish("error", reason=str(exc))
            else:
                self.release_input()
                self.report(request, "error", reason=str(exc))

    def progress(self, reason):
        self.report(self.active, "searching", reason=reason, confirmations=self.confirmations,
                    confirmation_frames=self.cfg["confirmation_frames"],
                    confidence=self.active.get("confidence", self.cfg["confidence"]))

    def check_deadline(self, check_camera=True):
        if not self.active:
            return
        now = time.monotonic()
        if check_camera and now-self.last_frame >= self.cfg["camera_timeout"]:
            self.finish("error", reason="camera_no_frames")
        elif self.active["timeout_sec"] > 0 and now-self.started >= self.active["timeout_sec"]:
            self.finish("completed" if self.active["continuous"] else "timeout", reason="duration_elapsed")

    def tick(self):
        self.check_deadline()
        if self.active and self.camera is not None:
            try:
                ok, frame = self.camera.read()
                if ok:
                    header = Header()
                    header.stamp = self.get_clock().now().to_msg()
                    header.frame_id = "c270_rgb"
                    self.process_frame(frame, header)
            except Exception as exc:
                if self.active:
                    self.finish("error", reason=str(exc))

    def on_image(self, msg):
        if self.active:
            try:
                self.process_frame(self.bridge.imgmsg_to_cv2(msg, "bgr8"), msg.header)
            except Exception as exc:
                if self.active:
                    self.finish("error", reason=str(exc))

    def process_frame(self, frame, header):
        self.check_deadline()
        if not self.active:
            return
        stamp = header.stamp.sec*10**9 + header.stamp.nanosec
        age = (self.get_clock().now().nanoseconds-stamp)/1e9
        if (stamp < self.start_ros_ns or stamp <= (self.last_stamp or 0) or
                age > self.cfg["camera_timeout"] or age < -self.cfg["camera_timeout"]):
            return
        self.last_frame = time.monotonic()
        self.last_stamp = stamp
        inference = {"confidence": self.active["confidence"]} if "confidence" in self.active else {}
        matches = [item for item in self.detector.detect(frame, **inference)
                   if item["class_name"].strip().lower() == self.active["class_name"]]
        self.check_deadline(check_camera=False)
        if not self.active:
            return
        now = time.monotonic()
        gap = (self.last_detection is None or now-self.last_detection > self.cfg["max_confirmation_gap"]
               or (stamp-self.last_detection_stamp)/1e9 > self.cfg["max_confirmation_gap"])
        previous = None if gap else self.candidate
        if matches:
            candidate = (max(matches, key=lambda item: bbox_iou(previous["bbox"], item["bbox"]))
                         if previous else max(matches, key=lambda item: item["confidence"]))
            consistent = previous is not None and bbox_iou(previous["bbox"], candidate["bbox"]) >= self.cfg["confirmation_iou"]
            self.confirmations = self.confirmations+1 if consistent else 1
            self.candidate, self.last_detection = candidate, now
            self.last_detection_stamp = stamp
        else:
            self.candidate, self.last_detection, self.confirmations = None, None, 0
            self.last_detection_stamp = None
        view = annotate_frame(frame, matches)
        cv2.putText(view, f"Confirmaciones: {self.confirmations}/{self.cfg['confirmation_frames']}",
                    (10, 25), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 220, 220), 2)
        annotated = self.bridge.cv2_to_imgmsg(view, encoding="bgr8")
        annotated.header = header
        self.video.publish(annotated)
        if self.confirmations >= self.cfg["confirmation_frames"]:
            detection = dict(detection=self.candidate, confirmations=self.confirmations,
                frame_id=header.frame_id,
                stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec},
                image_size={"width": frame.shape[1], "height": frame.shape[0]})
            if self.active["continuous"]:
                self.report(self.active, "observation", observation_state="detected", **detection)
                self.last_progress = "detected"
            else:
                self.finish("found", **detection)
        else:
            progress = (bool(matches), self.confirmations)
            if progress != self.last_progress:
                if self.active["continuous"]:
                    self.report(self.active, "observation",
                                observation_state="confirming" if matches else "not_detected",
                                confirmations=self.confirmations)
                else:
                    self.progress("confirming_detection" if matches else "no_target")
                self.last_progress = progress

    def finish(self, status, **details):
        request, self.active = self.active, None
        self.release_input()
        result = self.report(request, status, **details)
        self.completed[request["request_id"]] = (request, result)
        while len(self.completed) > 128:
            self.completed.popitem(last=False)
        self.get_logger().info(f"{request['class_name']}: {status} {details.get('reason', '')}")

    def release_input(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        if self.subscription is not None:
            self.destroy_subscription(self.subscription)
            self.subscription = None

    def destroy_node(self):
        if self.active:
            self.finish("cancelled", reason="node_shutdown")
        self.release_input()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = ObjectSearch()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

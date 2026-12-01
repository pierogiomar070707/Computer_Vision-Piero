"""Módulo A: registro y reconocimiento por pedidos ROS con IDs de correlación."""
from collections import OrderedDict
import json
import math
from pathlib import Path
import time

from ament_index_python.packages import get_package_share_directory
from cv_bridge import CvBridge
import cv2
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String

from .face_backend import FaceEngine
from .face_core import EnrollmentBuffer, FaceStore, face_box_iou


class PersonRegistry(Node):
    def __init__(self, engine=None, **kwargs):
        super().__init__("person_registry", **kwargs)
        defaults = {
            "input_topic": "/camera/image_raw",
            "request_topic": "/vision/person_request",
            "result_topic": "/vision/person_result",
            "annotated_topic": "/vision/person/image_annotated",
            "model_dir": str(Path(get_package_share_directory("robocup_vision")) / "models"),
            "data_dir": str(Path.home() / ".local/share/robocup_vision/people"),
            "face_detection_confidence": 0.8,
            "recognition_threshold": 0.45,
            "recognition_margin": 0.05,
            "registration_consistency": 0.45,
            "registration_samples": 5,
            "sample_interval": 0.3,
            "confirmation_frames": 3,
            "request_timeout": 30.0,
            "camera_timeout": 5.0,
            "processing_hz": 5.0,
            "min_face_size": 60,
            "min_blur": 30.0,
            "location_iou": 0.2,
            "publish_person_in_front": False,
            "front_on_request": False,
            "location_max_gap": 1.0,
        }
        for name, default in defaults.items():
            self.declare_parameter(name, default)
        self.cfg = {name: self.get_parameter(name).value for name in defaults}
        for name in ("face_detection_confidence", "recognition_threshold",
                     "recognition_margin", "registration_consistency", "location_iou"):
            if not 0 <= self.cfg[name] <= 1:
                raise ValueError(f"{name} debe estar entre 0 y 1")
        for name in ("sample_interval", "request_timeout", "camera_timeout", "processing_hz",
                     "registration_samples", "confirmation_frames", "min_face_size", "location_max_gap"):
            if not 0 < self.cfg[name] < float("inf"):
                raise ValueError(f"{name} debe ser positivo y finito")
        if not 0 <= self.cfg["min_blur"] < float("inf"):
            raise ValueError("min_blur debe ser no negativo y finito")
        self.store = FaceStore(self.cfg["data_dir"])
        self.engine = engine
        self.active = None
        self.subscription = None
        self.completed = OrderedDict()
        self.bridge = CvBridge()
        self.bridge.cvtype_to_name[16] = "8UC3"
        self.results = self.create_publisher(String, self.cfg["result_topic"], 10)
        self.video = self.create_publisher(Image, self.cfg["annotated_topic"], 10)
        self.create_subscription(String, self.cfg["request_topic"], self.on_request, 10)
        self.create_timer(0.1, self.check_deadline)
        if self.cfg["publish_person_in_front"]:
            if self.engine is None and self.store.records:
                self.engine = FaceEngine(self.cfg["model_dir"], self.cfg["face_detection_confidence"],
                                         self.cfg["min_face_size"], self.cfg["min_blur"])
            self.front = self.create_publisher(String, "/vision/persona_al_frente", 10)
            self.front_target = None
            self.front_deadline = 0.0
            if self.cfg["front_on_request"]:
                self.create_subscription(String, "/vision/verificar_destinatario", self.on_front_request, 10)
            self.front_last_frame = float("-inf")
            self.front_stamp = 0
            self.front_candidate, self.front_count = None, 0
            self.front_subscription = None
            if not self.cfg["front_on_request"]:
                self.front_subscription = self.create_subscription(
                    Image, self.cfg["input_topic"], self.on_front_image, qos_profile_sensor_data)
        self.get_logger().info(
            f"A listo: {self.cfg['input_topic']} | {len(self.store.records)} registros | "
            f"detección={self.cfg['face_detection_confidence']} | "
            f"similitud={self.cfg['recognition_threshold']} | datos={self.store.directory}")

    def emit(self, request, status, **details):
        result = {key: request.get(key, "") if isinstance(request.get(key, ""), str) else ""
                  for key in ("request_id", "action", "person_id", "person_name")}
        if type(request.get("timeout_sec")) is float and math.isfinite(request["timeout_sec"]):
            result["timeout_sec"] = request["timeout_sec"]
        result.update(status=status, **details)
        if "person_names" in request:
            result["person_names"] = request["person_names"]
        if "continuous" in request:
            result["continuous"] = request["continuous"]
        self.results.publish(String(data=json.dumps(result, ensure_ascii=False, allow_nan=False)))
        return result

    def on_request(self, msg):
        request = {}
        try:
            request = json.loads(msg.data)
            if not isinstance(request, dict):
                request = {}
                raise ValueError("expected_json_object")
            rid, action = request.get("request_id"), request.get("action")
            if not isinstance(rid, str) or not rid.strip() or len(rid) > 128:
                raise ValueError("invalid_request_id")
            if action not in ("register", "recognize", "locate", "cancel"):
                raise ValueError("invalid_action")
            if action == "cancel":
                if self.active and self.active["request_id"] == rid:
                    self.finish("cancelled")
                else:
                    self.emit(request, "rejected", reason="no_matching_active_request")
                return
            pid, name = request.get("person_id", ""), request.get("person_name", "")
            by_name = action == "recognize" and pid == ""
            if not isinstance(pid, str) or len(pid) > 128 or (not by_name and not pid.strip()):
                raise ValueError("invalid_person_id")
            if not isinstance(name, str) or len(name) > 256:
                raise ValueError("invalid_person_name")
            timeout = request.get("timeout_sec", self.cfg["request_timeout"])
            if type(timeout) not in (int, float):
                raise ValueError("invalid_timeout_sec")
            try:
                timeout = float(timeout)
            except OverflowError as exc:
                raise ValueError("invalid_timeout_sec") from exc
            if not math.isfinite(timeout) or timeout <= 0:
                raise ValueError("invalid_timeout_sec")
            continuous = request.get("continuous", action == "locate")
            if (type(continuous) is not bool or (continuous and action == "register")
                    or (action == "locate" and not continuous)):
                raise ValueError("invalid_continuous")
            names = request.get("person_names")
            group_ids = []
            if "person_names" in request:
                if (not by_name or not continuous or not isinstance(names, list) or len(names) < 2
                        or not all(isinstance(item, str) and item.strip() and len(item) <= 256 for item in names)):
                    raise ValueError("invalid_person_names")
                group_ids = [self.resolve_name(item) for item in names]
                if len(set(group_ids)) != len(group_ids):
                    raise ValueError("duplicate_person")
            elif by_name:
                pid = self.resolve_name(name)
                name = self.store.records[pid]["person_name"]
            request = dict(request_id=rid, action=action, person_id=pid,
                           person_name=name.strip(), timeout_sec=float(timeout), continuous=continuous)
            if group_ids:
                request["person_names"] = names
            if rid in self.completed:
                original, previous = self.completed[rid]
                if original == request:
                    self.results.publish(String(data=json.dumps(previous, ensure_ascii=False)))
                else:
                    self.emit(request, "rejected", reason="request_id_reused")
                return
            if self.active:
                if self.active == request:
                    self.emit(request, "registering" if action == "register" else "searching")
                else:
                    self.emit(request, "rejected", reason="busy")
                return
            exists = pid in self.store.records
            if action in ("recognize", "locate") and not exists and not group_ids:
                raise ValueError("unknown_person_id")
            if self.engine is None:
                self.engine = FaceEngine(self.cfg["model_dir"],
                    self.cfg["face_detection_confidence"], self.cfg["min_face_size"],
                    self.cfg["min_blur"])
            self.buffer = EnrollmentBuffer(self.cfg["registration_samples"],
                self.cfg["sample_interval"], self.cfg["registration_consistency"])
            self.active = request
            self.front_candidate, self.front_count = None, 0
            self.group_ids = group_ids
            self.group_confirmations = {}
            self.started = self.last_frame = time.monotonic()
            self.start_ros_ns = self.get_clock().now().nanoseconds
            self.last_processed = float("-inf")
            self.last_stamp = None
            self.confirmations = 0
            self.last_reason = "waiting_for_camera"
            self.last_progress = None
            self.location_box = None
            self.location_time = self.location_stamp = None
            self.subscription = self.create_subscription(
                Image, self.cfg["input_topic"], self.on_image, qos_profile_sensor_data)
            self.emit(request, "registering" if action == "register" else "searching",
                      replacing_existing=action == "register" and exists)
            self.get_logger().info(f"{rid}: {action} {pid} | plazo máximo {timeout:g} s")
        except ValueError as exc:
            self.emit(request if isinstance(request, dict) else {}, "rejected", reason=str(exc))
        except Exception as exc:
            if self.active is not None:
                self.finish("error", reason=str(exc))
            else:
                self.emit(request, "error", reason=str(exc))

    def check_deadline(self):
        if (self.cfg["publish_person_in_front"] and self.cfg["front_on_request"]
                and self.front_target is not None and time.monotonic() >= self.front_deadline):
            self.stop_front_search()
        if self.active is None:
            return
        now = time.monotonic()
        if now - self.last_frame >= self.cfg["camera_timeout"]:
            self.finish("error", reason="camera_no_frames")
        elif now - self.started >= self.active["timeout_sec"]:
            if self.active.get("continuous"):
                self.finish("completed", reason="duration_elapsed")
            else:
                self.finish("timeout", reason=self.last_reason)

    def on_image(self, msg):
        if self.active is None:
            return
        self.check_deadline()
        if self.active is None:
            return
        now = time.monotonic()
        stamp = (msg.header.stamp.sec, msg.header.stamp.nanosec)
        # No contar repetidamente el mismo fotograma o imágenes anteriores al pedido.
        if stamp == (0, 0) or (self.last_stamp is not None and stamp <= self.last_stamp):
            return
        if stamp != (0, 0):
            stamp_ns = stamp[0]*10**9+stamp[1]
            age = (self.get_clock().now().nanoseconds - stamp_ns) / 1e9
            if stamp_ns < self.start_ros_ns or age > self.cfg["camera_timeout"] or age < -self.cfg["camera_timeout"]:
                return
        self.last_frame = now
        if now - self.last_processed < 1 / self.cfg["processing_hz"]:
            return
        if now - self.last_processed > self.cfg["camera_timeout"]:
            self.buffer.reset()
            self.confirmations = 0
            self.group_confirmations.clear()
        self.last_processed = now
        self.last_stamp = stamp
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, "bgr8")
            faces = self.engine.extract(frame)
            # No publicar una coincidencia fuera del plazo tras una inferencia lenta.
            self.check_deadline()
            if self.active is None:
                return
            self.process_faces(frame, faces, msg.header, now)
        except Exception as exc:
            if self.active:
                self.finish("error", reason=str(exc))

    def on_front_request(self, msg):
        self.stop_front_search()
        self.front_target = msg.data.strip() or None
        if self.front_target is None:
            return
        self.front_stamp = 0
        self.front_last_frame = float("-inf")
        self.front_subscription = self.create_subscription(
            Image, self.cfg["input_topic"], self.on_front_image,
            QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT))
        self.front_deadline = time.monotonic() + 65.0
        self.front_candidate, self.front_count = None, 0
        self.get_logger().info(f"Verificando destinatario: {self.front_target}")

    def stop_front_search(self):
        self.front_target = None
        if self.front_subscription is not None:
            self.destroy_subscription(self.front_subscription)
            self.front_subscription = None

    def on_front_image(self, msg):
        on_request = self.cfg["front_on_request"]
        if on_request and self.front_target is None:
            return
        if on_request and time.monotonic() >= self.front_deadline:
            self.stop_front_search()
            return
        if self.active is not None or not self.store.records or self.engine is None:
            return
        now = time.monotonic()
        stamp = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
        age = (self.get_clock().now().nanoseconds - stamp) / 1e9
        # Una suscripción recién creada recibe imágenes nuevas aunque la fuente
        # use otra época (por ejemplo, una grabación o una cámara con reloj propio).
        if not on_request and (stamp <= self.front_stamp or abs(age) > self.cfg["location_max_gap"]):
            return
        elapsed = now - self.front_last_frame
        if elapsed < 1 / self.cfg["processing_hz"]:
            return
        if elapsed > self.cfg["location_max_gap"]:
            self.front_candidate, self.front_count = None, 0
        self.front_last_frame, self.front_stamp = now, stamp
        try:
            frame = self.bridge.imgmsg_to_cv2(msg, "bgr8")
            faces = self.engine.extract(frame)
            middle = frame.shape[1] / 2
            pid = None
            face = None
            score = None
            if faces:
                # Priorizar el rostro más centrado, incluso si es desconocido.
                face = min(faces, key=lambda face: abs((face["bbox"][0] + face["bbox"][2]) / 2 - middle))
                center = (face["bbox"][0] + face["bbox"][2]) / 2
                if abs(center - middle) <= middle / 2 and face["embedding"] is not None:
                    scores = self.store.scores(face["embedding"])
                    ranked = sorted(scores, key=scores.get, reverse=True)
                    best = ranked[0]
                    score = scores[best]
                    if scores[best] >= self.cfg["recognition_threshold"] and (
                        len(ranked) == 1 or scores[best] - scores[ranked[1]] >= self.cfg["recognition_margin"]
                    ):
                        pid = best
        except Exception as exc:
            self.front_candidate, self.front_count = None, 0
            self.get_logger().warning(f"Reconocimiento al frente: {exc}", throttle_duration_sec=5.0)
            return
        if self.cfg["front_on_request"] and pid != self.front_target:
            pid = None
        if face is not None:
            x1, y1, x2, y2 = map(int, face["bbox"])
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 220, 0) if pid else (0, 180, 255), 2)
        if pid is None:
            self.front_candidate, self.front_count = None, 0
            target = self.front_target
            name = self.store.records.get(target, {}).get("person_name") or target
            label = f"Entrega: buscando a {name}" if name else "Buscando rostro centrado"
            self.publish_view(frame, msg.header, label)
            return
        if pid != self.front_candidate:
            self.front_candidate, self.front_count = pid, 0
        required = self.cfg["confirmation_frames"]
        self.front_count = min(self.front_count + 1, required)
        name = self.store.records[pid]["person_name"] or pid
        label = f"Entrega: {name} ({pid}) | {self.front_count}/{required} | {score:.2f}"
        self.publish_view(frame, msg.header, label)
        if (self.front_count >= required
                and (on_request or abs(self.get_clock().now().nanoseconds - stamp) / 1e9 <= self.cfg["location_max_gap"])):
            if on_request:
                self.stop_front_search()
            self.front.publish(String(data=pid))

    def resolve_name(self, name):
        target = " ".join(name.split()).casefold()
        if not target:
            raise ValueError("invalid_person_name")
        matches = [
            pid for pid, record in self.store.records.items()
            if " ".join(record["person_name"].split()).casefold() == target
        ]
        if not matches:
            raise ValueError("unknown_person_name")
        if len(matches) > 1:
            raise ValueError("ambiguous_person_name")
        return matches[0]

    def process_group(self, frame, faces, header):
        view = frame.copy()
        candidates = {}
        for face in faces:
            if face["embedding"] is None:
                continue
            scores = self.store.scores(face["embedding"])
            ranked = sorted(scores, key=scores.get, reverse=True)
            pid = ranked[0]
            score = scores[pid]
            if pid in self.group_ids and score >= self.cfg["recognition_threshold"] and (
                len(ranked) == 1 or score - scores[ranked[1]] >= self.cfg["recognition_margin"]
            ):
                candidates.setdefault(pid, []).append((face, score))

        confirmations = {}
        for pid, matches in candidates.items():
            if len(matches) != 1:
                continue
            face, score = matches[0]
            count = min(self.group_confirmations.get(pid, 0) + 1, self.cfg["confirmation_frames"])
            confirmations[pid] = count
            if count < self.cfg["confirmation_frames"]:
                continue
            name = self.store.records[pid]["person_name"]
            x1, y1, x2, y2 = face["bbox"]
            cv2.rectangle(view, (x1, y1), (x2, y2), (0, 220, 0), 2)
            cv2.putText(view, name, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.55, (0, 220, 0), 2)
            self.emit(self.active, "observation", observation_state="recognized",
                      person_id=pid, person_name=name, similarity=round(score, 4),
                      bbox=face["bbox"], frame_id=header.frame_id,
                      stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec})
        self.group_confirmations = confirmations
        self.publish_view(view, header, "Reconocimiento de grupo")

    def process_faces(self, frame, faces, header, now):
        if self.group_ids:
            self.process_group(frame, faces, header)
            return
        if self.active["action"] == "locate":
            self.process_location(frame, faces, header, now)
            return
        view = frame.copy()
        for face in faces:
            x1, y1, x2, y2 = face["bbox"]
            cv2.rectangle(view, (x1, y1), (x2, y2), (0, 220, 220), 2)
        request = self.active
        reason = "multiple_faces" if len(faces) > 1 else "no_face"
        if len(faces) == 1:
            face = faces[0]
            reason = face["quality"]
            if face["embedding"] is not None:
                vector = face["embedding"]
                pid = request["person_id"]
                if request["action"] == "register":
                    # Un re-registro debe poder coincidir con su propio ID anterior.
                    scores = {other_id: score for other_id, score in self.store.scores(vector).items()
                              if other_id != pid}
                    if scores and max(scores.values()) >= self.cfg["recognition_threshold"]:
                        self.finish("rejected", reason="face_already_registered")
                        return
                    try:
                        complete = self.buffer.add(vector, now)
                    except ValueError as exc:
                        self.finish("rejected", reason=str(exc))
                        return
                    if complete:
                        updated = self.store.register(pid, request["person_name"], self.buffer.samples)
                        name = self.store.records[pid]["person_name"] or pid
                        self.publish_view(view, header, f"Registro confirmado: {name} ({pid})")
                        self.finish("registered", sample_count=len(self.buffer.samples),
                                    updated_existing=updated,
                                    person_name=self.store.records[pid]["person_name"])
                        return
                    reason = "collecting_samples"
                else:
                    accepted, score = self.store.match(vector, pid,
                        self.cfg["recognition_threshold"], self.cfg["recognition_margin"])
                    self.confirmations = self.confirmations + 1 if accepted else 0
                    if self.confirmations >= self.cfg["confirmation_frames"]:
                        if request.get("continuous"):
                            self.confirmations = self.cfg["confirmation_frames"]
                            name = self.store.records[pid]["person_name"]
                            self.publish_view(view, header, f"{name or pid} | {pid}")
                            self.emit(request, "observation", observation_state="recognized",
                                person_name=name, similarity=round(score, 4), bbox=face["bbox"],
                                frame_id=header.frame_id,
                                stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec})
                            self.last_reason = "recognized"
                            self.last_progress = None
                            return
                        self.publish_view(view, header, "found")
                        self.finish("found", person_name=self.store.records[pid]["person_name"],
                            similarity=round(score, 4), bbox=face["bbox"],
                            center=[(face["bbox"][0]+face["bbox"][2])//2,
                                    (face["bbox"][1]+face["bbox"][3])//2],
                            image_size={"width": frame.shape[1], "height": frame.shape[0]},
                            frame_id=header.frame_id,
                            stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec})
                        return
                    reason = "confirming_match" if accepted else "target_not_matched"
        if reason not in ("collecting_samples", "confirming_match"):
            self.buffer.reset()
            self.confirmations = 0
        self.last_reason = reason
        progress = (reason, len(self.buffer.samples), self.confirmations)
        if progress != self.last_progress:
            state = ("not_visible" if reason == "no_face" else "ambiguous" if reason == "multiple_faces"
                     else "unconfirmed" if reason == "confirming_match" else "not_matched")
            self.emit(request, "observation" if request.get("continuous") else
                      "registering" if request["action"] == "register" else "searching",
                      reason=reason, sample_count=len(self.buffer.samples),
                      confirmations=self.confirmations,
                      observation_state=state if request.get("continuous") else "",
                      stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec})
            self.last_progress = progress
        label = f"{request['action']}: {reason}"
        if request["action"] == "register":
            pid = request["person_id"]
            name = request["person_name"] or pid
            count = len(self.buffer.samples)
            label = f"Registro: {name} ({pid}) | {count}/{self.cfg['registration_samples']}"
        self.publish_view(view, header, label)

    def process_location(self, frame, faces, header, now):
        request = self.active
        pid = request["person_id"]
        candidates = []
        view = frame.copy()
        for face in faces:
            x1, y1, x2, y2 = face["bbox"]
            cv2.rectangle(view, (x1, y1), (x2, y2), (0, 220, 220), 2)
            if face["embedding"] is not None:
                accepted, score = self.store.match(face["embedding"], pid,
                    self.cfg["recognition_threshold"], self.cfg["recognition_margin"])
                if accepted:
                    candidates.append((face, score))
        stamp_ns = header.stamp.sec*10**9+header.stamp.nanosec
        state = "not_visible" if not faces else "ambiguous" if len(candidates) > 1 else "not_matched"
        reason = "no_face" if not faces else "target_ambiguous" if len(candidates) > 1 else "target_not_matched"
        details = dict(frame_id=header.frame_id,
            stamp={"sec": header.stamp.sec, "nanosec": header.stamp.nanosec},
            image_size={"width": frame.shape[1], "height": frame.shape[0]},
            face_count=len(faces), target_count=len(candidates))
        label = f"locate {pid}: {state}"
        if len(candidates) == 1:
            face, score = candidates[0]
            consistent = (self.location_box is not None and self.location_time is not None
                and now-self.location_time <= self.cfg["location_max_gap"]
                and 0 < (stamp_ns-self.location_stamp)/1e9 <= self.cfg["location_max_gap"]
                and face_box_iou(self.location_box, face["bbox"]) >= self.cfg["location_iou"])
            self.confirmations = min(self.confirmations+1, self.cfg["confirmation_frames"]) if consistent else 1
            self.location_box, self.location_time, self.location_stamp = face["bbox"], now, stamp_ns
            state = "recognized" if self.confirmations >= self.cfg["confirmation_frames"] else "unconfirmed"
            reason = "target_confirmed" if state == "recognized" else "confirming_target"
            label = f"locate {pid}: {state} {self.confirmations}/{self.cfg['confirmation_frames']}"
            if state == "recognized":
                x1, y1, x2, y2 = face["bbox"]
                center = [(x1+x2)//2, (y1+y2)//2]
                name = self.store.records[pid]["person_name"]
                details.update(person_name=name, similarity=round(score, 4), bbox=face["bbox"],
                    center=center, horizontal_offset=round((center[0]-frame.shape[1]/2)/(frame.shape[1]/2), 4))
                cv2.rectangle(view, (x1,y1), (x2,y2), (0,220,0), 3)
                label = f"{name or pid} | {pid} | {score:.3f}"
        else:
            self.location_box = self.location_time = self.location_stamp = None
            self.confirmations = 0
        self.last_reason = reason
        self.publish_view(view, header, label)
        self.emit(request, "observation", observation_state=state, reason=reason,
                  confirmations=self.confirmations, **details)

    def publish_view(self, frame, header, label):
        cv2.putText(frame, label, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 220), 2)
        msg = self.bridge.cv2_to_imgmsg(frame, encoding="bgr8")
        msg.header = header
        self.video.publish(msg)

    def finish(self, status, **details):
        request = self.active
        self.active = None
        if self.subscription is not None:
            self.destroy_subscription(self.subscription)
            self.subscription = None
        result = self.emit(request, status, **details)
        self.completed[request["request_id"]] = (request, result)
        while len(self.completed) > 128:
            self.completed.popitem(last=False)
        self.get_logger().info(f"{request['person_id']}: {status} {details.get('reason', '')}")

    def destroy_node(self):
        if self.active:
            self.finish("cancelled", reason="node_shutdown")
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = PersonRegistry()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

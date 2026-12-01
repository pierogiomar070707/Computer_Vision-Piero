"""Traduce las solicitudes de HRI al protocolo JSON de Visión."""
import json
import time
from functools import partial
from uuid import uuid4

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String


class HriVisionBridge(Node):
    def __init__(self):
        super().__init__("hri_vision_bridge")
        self.pending = {}
        self.declare_parameter("search_timeout", 29.0)
        channels = (
            ("register", "person_id", "registered", "/vision/registrar_persona",
             "/vision/person_request", "/vision/person_result", "/vision/persona_registrada"),
            ("search", "class_name", "found", "/vision/buscar_objeto",
             "/vision/search_request", "/vision/search_result", "/detected_object"),
        )
        for action, key, success, incoming, request, result, outgoing in channels:
            request_pub = self.create_publisher(String, request, 10)
            result_pub = self.create_publisher(String, outgoing, 10)
            self.create_subscription(
                String, incoming, partial(self.forward, action, key, request_pub), 10)
            self.create_subscription(
                String, result, partial(self.reply, action, key, success, result_pub), 10)

    def forward(self, action, key, publisher, msg):
        value = msg.data.strip()
        if not value:
            return
        timeout = self.get_parameter("search_timeout").value if action == "search" else 29.0
        request = dict(request_id=uuid4().hex, action=action, timeout_sec=timeout)
        if action == "register" and value.startswith("{"):
            try:
                data = json.loads(value)
                value = data["person_id"]
                name = data["person_name"]
                if not isinstance(value, str) or not isinstance(name, str) or not value.strip():
                    return
            except (ValueError, KeyError, TypeError):
                return
            request["person_name"] = name
        request[key] = value if action == "register" else value.lower()
        self.pending[action] = (request, value, time.monotonic() + timeout + 0.5)
        publisher.publish(String(data=json.dumps(request)))

    def reply(self, action, key, success, publisher, msg):
        pending = self.pending.get(action)
        if pending is None:
            return
        request, value, deadline = pending
        if time.monotonic() >= deadline:
            self.pending.pop(action)
            return
        try:
            result = json.loads(msg.data)
        except ValueError:
            return
        if not isinstance(result, dict) or any(
            result.get(field) != request[field] for field in ("request_id", "action", key)
        ):
            return
        status = result.get("status")
        if status == success:
            publisher.publish(String(data=value))
        if status in (success, "error", "timeout", "cancelled", "rejected", "completed"):
            self.pending.pop(action)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = HriVisionBridge()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

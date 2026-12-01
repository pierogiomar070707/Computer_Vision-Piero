"""Demo común A→B por ROS. HRI y eventos de Navegación se introducen a mano."""
import json
import math
from queue import Empty, Queue
import sys
from threading import Thread

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, DurabilityPolicy
from std_msgs.msg import String

from .integration_flow import HELP, IntegrationFlow


class VisionABDemo(Node):
    def __init__(self, interactive=True, **kwargs):
        super().__init__("vision_ab_demo", **kwargs)
        defaults = dict(person_request_topic="/vision/person_request",
                        person_result_topic="/vision/person_result",
                        search_request_topic="/vision/search_request",
                        search_result_topic="/vision/search_result",
                        registration_timeout=60.0, recognition_timeout=90.0, search_timeout=0.0,
                        recipient_timeout=90.0, observation_timeout=2.0,
                        allow_orders_before_arrival=True)
        for name, value in defaults.items():
            self.declare_parameter(name, value)
        cfg = {name: self.get_parameter(name).value for name in defaults}
        for name in ("registration_timeout", "recognition_timeout", "search_timeout", "recipient_timeout", "observation_timeout"):
            if not math.isfinite(cfg[name]) or cfg[name] < 0 or (name != "search_timeout" and cfg[name] == 0):
                raise ValueError(f"{name}: plazo inválido")
        self.flow = IntegrationFlow(cfg["registration_timeout"], cfg["recognition_timeout"],
                                    cfg["search_timeout"], cfg["recipient_timeout"], cfg["observation_timeout"],
                                    allow_orders_before_arrival=cfg["allow_orders_before_arrival"])
        self.requests = {
            "A": self.create_publisher(String, cfg["person_request_topic"], 10),
            "B": self.create_publisher(String, cfg["search_request_topic"], 10),
        }
        self.create_subscription(String, cfg["person_result_topic"], lambda m: self.on_result("A", m), 10)
        self.create_subscription(String, cfg["search_result_topic"], lambda m: self.on_result("B", m), 10)
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.states = self.create_publisher(String, "/demo/vision_ab/state", qos)
        self.results = self.create_publisher(String, "/demo/vision_ab/result", 10)
        self.recipient_events = self.create_publisher(String, "/demo/vision_ab/recipient_event", 10)
        self.last_event_sequence = 0
        self.commands = Queue()
        self.create_timer(.1, self.read_command)
        self.create_timer(.2, self.check_observation)
        self.publish_state()
        if interactive:
            print(HELP, flush=True)
            if sys.stdin.isatty():
                Thread(target=self.read_terminal, daemon=True).start()

    def read_terminal(self):
        import readline  # Registra el editor de línea que usa input() en la terminal.

        while True:
            try:
                line = input("visión> ")
            except EOFError:
                return
            self.commands.put(line)

    def read_command(self):
        try:
            command = self.commands.get_nowait()
        except Empty:
            return
        try:
            self.command(command)
        except ValueError as exc:
            print(str(exc), flush=True)

    def command(self, line):
        self.check_observation()
        connected = {module for module, pub in self.requests.items() if pub.get_subscription_count()}
        try:
            outgoing = self.flow.command(line, connected)
        except ValueError:
            self.publish_state()
            raise
        if outgoing:
            module, request = outgoing
            self.requests[module].publish(String(data=json.dumps(request, ensure_ascii=False)))
            print(f"→ {module}: {json.dumps(request, ensure_ascii=False)}", flush=True)
        elif line.strip().lower() == "ayuda":
            print(HELP, flush=True)
        elif line.strip().lower() == "llegada":
            print("Llegada a sala CONFIRMADA A MANO. No se movió el robot. Ahora: siguiente para la cola, o buscar spoon para una prueba individual", flush=True)
        elif line.strip().lower() == "agarrado":
            print("Agarre CONFIRMADO A MANO; no se ejecutó garra. Siguiente: regreso_sala", flush=True)
        elif line.strip().lower() == "regreso_sala":
            print("Regreso CONFIRMADO A MANO. Siguiente: localizar_destinatario --timeout 90", flush=True)
        elif line.strip().lower() == "detenido":
            print("Parada confirmada a mano. Si estás atendiendo la cola, escribe entregado después de entregar.", flush=True)
        else:
            print(json.dumps(self.flow.snapshot(), ensure_ascii=False), flush=True)
        self.publish_state()

    def on_result(self, module, msg):
        try:
            result = json.loads(msg.data)
        except (ValueError, TypeError):
            return
        if isinstance(result, dict) and result.get("action") == "locate" and result.get("status") == "observation":
            pending = self.flow.pending
            if (not pending or module != "A" or pending["request"]["action"] != "locate"
                    or result.get("person_id") != pending["request"]["person_id"]
                    or result.get("request_id") != pending["request"]["request_id"]):
                return
            stamp_ns = self.observation_stamp(result)
            if stamp_ns is None:
                return
            age = (self.get_clock().now().nanoseconds-stamp_ns)/1e9
            if age < -self.flow.observation_timeout or age >= self.flow.observation_timeout:
                return
            if stamp_ns <= pending.get("last_observation_stamp", 0):
                return
            pending["last_observation_stamp"] = stamp_ns
        experimental_search = bool(module == "B" and self.flow.pending
                                   and self.flow.pending["request"].get("continuous"))
        last_delivery = self.flow.last_delivery
        if not self.flow.result(module, result):
            return
        print(f"← {module}: {json.dumps(result, ensure_ascii=False)}", flush=True)
        status = result["status"]
        if status == "registered":
            person = self.flow.person
            print(f"Registro confirmado: {person['person_name'] or '(sin nombre)'} | {person['person_id']}. "
                  "Siguiente: escribe llegada cuando quieras simular el arribo a sala.", flush=True)
        elif experimental_search:
            if status in {"completed", "cancelled", "error", "rejected"}:
                print("Terminó la búsqueda experimental.", flush=True)
        elif module == "B" and status in {"found", "cancelled", "timeout", "error", "rejected"}:
            self.results.publish(String(data=json.dumps(self.flow.last_search, ensure_ascii=False)))
            if status == "found":
                print(f"VISIÓN COMPLETADA: {self.flow.person['person_id']} pidió {result['class_name']}. "
                      "Objeto confirmado. Aproximación, agarre y entrega NO ejecutados.", flush=True)
            else:
                print("B terminó sin found. Puedes reintentar buscar o iniciar un registro nuevo.", flush=True)
        if self.flow.last_delivery is not last_delivery:
            person = self.flow.last_delivery["person"]["person_name"]
            print(f"Entrega confirmada a mano para {person}. Usa siguiente si queda un pedido.", flush=True)
        self.publish_state()

    @staticmethod
    def observation_stamp(result):
        stamp = result.get("stamp", {})
        if not isinstance(stamp, dict):
            return None
        sec, nanosec = stamp.get("sec"), stamp.get("nanosec")
        if type(sec) is not int or type(nanosec) is not int or not 0 <= nanosec < 10**9:
            return None
        value = sec*10**9+nanosec
        return value if value > 0 else None

    def check_observation(self):
        observation = self.flow.observation
        if self.flow.pending and self.flow.pending["request"]["action"] == "locate" and observation:
            stamp = self.observation_stamp(observation)
            if stamp is not None:
                age = (self.get_clock().now().nanoseconds-stamp)/1e9
                if age >= self.flow.observation_timeout:
                    self.flow.recipient_observed_at = self.flow.clock()-self.flow.observation_timeout
        if self.flow.expire_observation():
            self.publish_state()

    def publish_state(self):
        event = self.flow.recipient_event
        if event and event["sequence"] != self.last_event_sequence:
            self.last_event_sequence = event["sequence"]
            self.recipient_events.publish(String(data=json.dumps(event, ensure_ascii=False)))
            print(f"DESTINATARIO (SIMULACIÓN): {event['kind']} | {event['reason']}", flush=True)
        self.states.publish(String(data=json.dumps(self.flow.snapshot(), ensure_ascii=False)))

    def destroy_node(self):
        if self.flow.pending:
            pending = self.flow.pending
            if rclpy.ok(context=self.context):
                try:
                    self.requests[pending["module"]].publish(String(data=json.dumps(
                        dict(request_id=pending["request"]["request_id"], action="cancel"))))
                except Exception as exc:
                    self.get_logger().warning(f"No se pudo enviar cancelación al cerrar: {exc}")
            self.get_logger().warning("Cierre con operación activa: cancelación NO confirmada. "
                                      "Comprueba A/B. Para cierre verificado usa cancelar y espera antes de Ctrl+C.")
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = VisionABDemo()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

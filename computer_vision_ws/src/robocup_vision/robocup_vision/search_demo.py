"""Orquestador de prueba: convierte órdenes de terminal en solicitudes de búsqueda."""
import json
import math
from queue import Empty, Queue
import shlex
import sys
from threading import Thread
from uuid import uuid4

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String
from std_srvs.srv import Trigger


HELP = """B · Orquestador de prueba
  spoon                         Busca usando el plazo por defecto de B (0=sin límite).
  buscar spoon --timeout 60      Busca hasta 60 s; termina antes si confirma el objeto.
  spoon --timeout 0              Busca sin límite de tiempo, hasta encontrar o cancelar.
  cancelar                      Cancela el pedido activo y espera su confirmación ROS.
  ayuda                         Muestra estos comandos.
Confianza, confirmaciones y vigilancia de cámara se configuran al arrancar B.
"""


def parse_search_command(command):
    words = shlex.split(command)
    if not words:
        raise ValueError("Escribe una clase o ayuda.")
    if len(words) == 1 and words[0].lower() in {"cancelar", "ayuda"}:
        return words[0].lower(), None, None
    if words[0].lower() == "buscar":
        words = words[1:]
    timeout = None
    if "--timeout" in words:
        index = words.index("--timeout")
        if words.count("--timeout") != 1 or index != len(words)-2:
            raise ValueError("Usa: spoon --timeout SEGUNDOS (0=sin límite)")
        try:
            timeout = float(words[-1])
        except ValueError as exc:
            raise ValueError("--timeout debe ser un número no negativo") from exc
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("--timeout debe ser no negativo y finito; 0=sin límite")
        words = words[:index]
    if len(words) != 1 or words[0].startswith("--") or words[0].lower() in {"ayuda", "cancelar"}:
        raise ValueError("Usa: buscar spoon --timeout 60, spoon, cancelar o ayuda")
    return "search", words[0].strip().lower(), timeout


class SearchDemo(Node):
    def __init__(self):
        super().__init__("search_demo")
        self.pending = None
        self.commands = Queue()
        self.requests = self.create_publisher(String, "/vision/search_request", 10)
        self.create_subscription(String, "/demo/object_order", self.order, 10)
        self.create_subscription(String, "/vision/search_result", self.result, 10)

        self.available_classes = None
        print(HELP, flush=True)
        if sys.stdin.isatty():
            print("Simulador HRI. Esperando la lista de objetos del Módulo B…", flush=True)
            self.classes_client = self.create_client(Trigger, "/vision/list_classes")
            self.classes_timer = self.create_timer(0.5, self.request_classes)
            self.create_timer(0.1, self.read_command)
            Thread(target=self.read_terminal, daemon=True).start()

    def request_classes(self):
        if not self.classes_client.service_is_ready():
            return
        self.classes_timer.cancel()
        future = self.classes_client.call_async(Trigger.Request())
        future.add_done_callback(self.show_classes)

    def show_classes(self, future):
        try:
            response = future.result()
            if not response.success:
                self.get_logger().error(f"No se pudo leer el modelo: {response.message}")
                return
            names = json.loads(response.message)
        except Exception as exc:
            self.get_logger().error(f"No se pudo recibir la lista de objetos: {exc}")
            return

        self.available_classes = {name.strip().lower() for name in names}
        lines = ["Objetos disponibles en el modelo:"]
        lines.extend(f"  {index}. {name}" for index, name in enumerate(names, 1))
        lines.append("Escribe una clase, por ejemplo spoon --timeout 60; o ayuda.")
        print("\n".join(lines), flush=True)

    def read_terminal(self):
        for line in sys.stdin:
            self.commands.put(line)

    def read_command(self):
        try:
            command = self.commands.get_nowait()
        except Empty:
            return
        self.request_object(command)

    def order(self, msg):
        self.request_object(msg.data)

    def request_object(self, command):
        try:
            action, target, timeout = parse_search_command(command)
        except ValueError as exc:
            self.get_logger().warning(str(exc))
            return
        if action == "ayuda":
            print(HELP, flush=True)
            return
        if action == "cancelar":
            if self.pending:
                self.requests.publish(String(data=json.dumps(
                    {"request_id": self.pending, "action": "cancel"})))
                print("Cancelación enviada; esperando cancelled de B.", flush=True)
            else:
                self.get_logger().warning("No hay búsqueda activa.")
            return
        if self.pending is not None:
            self.get_logger().warning("Envía una clase mientras el orquestador está libre.")
            return
        if self.available_classes is not None and target not in self.available_classes:
            self.get_logger().warning("Esa clase no aparece en la lista del modelo.")
            return
        if not self.requests.get_subscription_count():
            self.get_logger().warning("El módulo B todavía no está conectado. Reenvía la orden.")
            return
        self.pending = uuid4().hex
        request = String()
        payload = {"request_id": self.pending, "class_name": target, "action": "search"}
        if timeout is not None:
            payload["timeout_sec"] = timeout
        request.data = json.dumps(payload)
        self.requests.publish(request)
        print(f"Enviado a B: {request.data}", flush=True)

    def result(self, msg):
        try:
            result = json.loads(msg.data)
            if not isinstance(result, dict):
                return
            request_id = result["request_id"]
            status = result["status"]
            target = result["class_name"]
        except (ValueError, TypeError, KeyError):
            return
        if request_id != self.pending:
            return
        if status == "searching":
            duration = result.get("timeout_sec", 0)
            label = "sin límite" if duration == 0 else f"{duration:g} s"
            print(f"Estamos buscando {target} | plazo {label} | "
                  f"confirmaciones {result.get('confirmations', 0)}/{result.get('confirmation_frames', '?')}.", flush=True)
            return
        if status == "found":
            confidence = result["detection"]["confidence"]
            print(f"Objeto detectado: {target} (confianza {confidence:.0%}).", flush=True)
        elif status == "timeout":
            print(f"No se detectó {target} dentro del tiempo de búsqueda.", flush=True)
        elif status == "cancelled":
            print(f"Búsqueda de {target} cancelada.", flush=True)
        elif status in {"error", "rejected"}:
            print(f"No se pudo buscar {target}: {result.get('reason', status)}.", flush=True)
        else:
            return
        self.pending = None
        print("Puedes escribir otra clase.", flush=True)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = SearchDemo()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

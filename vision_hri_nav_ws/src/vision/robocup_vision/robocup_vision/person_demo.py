"""Orquestador de prueba de A: registrar, reconocer y cancelar desde terminal."""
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


HELP = """Módulo A · Orquestador de prueba
Dos alternativas para el MISMO registro (elige una, no ambas):
  registrar Piero            La demo genera y muestra el person_id.
  registrar_id invitado_1 Piero   Tú eliges el person_id para simular el orquestador.
  registrar_id invitado_2    Mismo registro, sin nombre todavía.
Repetir registrar_id con el mismo ID actualiza su registro al completar la captura.
Si falla, se cancela o vence el tiempo, se conserva el anterior.
  reconocer invitado_1      Busca el rostro de ese ID.
  reconocer ultimo          Busca el último registro completado en esta demo.
  reconocer ultimo --continuo --timeout 90   Mantiene la inferencia hasta terminar el plazo.
  localizar invitado_1 --timeout 90   Localiza ese ID entre varios rostros; siempre continuo.
  localizar ultimo --timeout 90
Plazo máximo opcional, en segundos, para un pedido concreto:
  registrar Piero --timeout 60
  registrar_id invitado_1 Piero --timeout 60
  reconocer invitado_1 --timeout 90
  reconocer ultimo --timeout 90
Sin --timeout se usa request_timeout del nodo A (30 s por defecto).
  cancelar                  Cancela el pedido activo.
  ayuda                     Muestra estos comandos.
Usa comillas para nombres con espacios. Ctrl+C cierra la demo.
"""


def parse_timeout(words):
    """Opción final, separada del nombre: no confundir plazo con nombre o ID."""
    if "--timeout" not in words:
        return words, None
    index = words.index("--timeout")
    if words.count("--timeout") != 1 or index != len(words) - 2:
        raise ValueError("Usa --timeout SEGUNDOS al final; ejemplo: reconocer invitado_1 --timeout 60")
    try:
        timeout = float(words[-1])
    except ValueError as exc:
        raise ValueError("--timeout debe ser un número positivo de segundos") from exc
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("--timeout debe ser positivo y finito")
    if words[0].lower() not in {"registrar", "registrar_id", "reconocer", "localizar"}:
        raise ValueError("--timeout aplica a registrar, registrar_id, reconocer o localizar")
    return words[:index], timeout


class PersonDemo(Node):
    def __init__(self):
        super().__init__("person_demo")
        self.declare_parameter("request_topic", "/vision/person_request")
        self.declare_parameter("result_topic", "/vision/person_result")
        self.requests = self.create_publisher(
            String, self.get_parameter("request_topic").value, 10)
        self.create_subscription(String, self.get_parameter("result_topic").value,
                                 self.on_result, 10)
        self.pending = None
        self.last_person = None
        self.queue = Queue()
        self.create_timer(0.1, self.read_command)
        print(HELP, flush=True)
        if sys.stdin.isatty():
            Thread(target=self.read_terminal, daemon=True).start()
        else:
            print("Sin terminal interactiva: publica solicitudes ROS directamente.", flush=True)

    def read_terminal(self):
        for line in sys.stdin:
            self.queue.put(line)

    def read_command(self):
        try:
            line = self.queue.get_nowait()
        except Empty:
            return
        try:
            self.command(shlex.split(line))
        except ValueError as exc:
            print(str(exc), flush=True)

    def command(self, words):
        if not words:
            return
        continuous = "--continuo" in words
        if continuous:
            if words[0].lower() not in ("reconocer", "localizar") or words.count("--continuo") != 1:
                raise ValueError("--continuo solo se usa una vez con reconocer")
            words = [word for word in words if word != "--continuo"]
        words, timeout = parse_timeout(words)
        action = words[0].lower()
        if action == "ayuda":
            print(HELP, flush=True)
            return
        if action == "cancelar":
            if self.pending:
                self.requests.publish(String(data=json.dumps(
                    dict(request_id=self.pending, action="cancel"))))
            else:
                print("No hay pedido activo.", flush=True)
            return
        if self.pending:
            raise ValueError("Hay un pedido activo. Espera o escribe cancelar.")
        name = ""
        if action == "registrar" and len(words) >= 2:
            pid, name, operation = "persona_" + uuid4().hex[:12], " ".join(words[1:]), "register"
        elif action == "registrar_id" and len(words) >= 2:
            pid, name, operation = words[1], " ".join(words[2:]), "register"
        elif action in ("reconocer", "localizar") and len(words) == 2:
            pid, operation = words[1], "locate" if action == "localizar" else "recognize"
            continuous = continuous or operation == "locate"
            if pid == "ultimo":
                pid = self.last_person
            if not pid:
                raise ValueError("No hay último registro. Usa reconocer PERSON_ID.")
        else:
            raise ValueError("Comando inválido. Escribe ayuda.")
        if not self.requests.get_subscription_count():
            raise ValueError("A todavía no está conectado. Repite la orden cuando esté listo.")
        self.pending = uuid4().hex
        request = dict(request_id=self.pending, action=operation,
                       person_id=pid, person_name=name)
        if timeout is not None:
            request["timeout_sec"] = timeout
        if continuous:
            request["continuous"] = True
        self.requests.publish(String(data=json.dumps(request, ensure_ascii=False)))
        print(f"Enviado: {json.dumps(request, ensure_ascii=False)}", flush=True)

    def on_result(self, msg):
        try:
            result = json.loads(msg.data)
            if not isinstance(result, dict) or result.get("request_id") != self.pending:
                return
            status, pid = result["status"], result["person_id"]
        except (ValueError, TypeError, KeyError):
            return
        print(json.dumps(result, ensure_ascii=False), flush=True)
        if status == "registered":
            self.last_person = pid
            label = "Registro actualizado" if result.get("updated_existing") else "Persona registrada"
            print(f"{label}: {result.get('person_name') or '(sin nombre)'} | ID {pid}", flush=True)
        elif status == "found":
            print(f"Persona reconocida: {pid} | similitud {result['similarity']:.3f}", flush=True)
        if status in {"registered", "found", "cancelled", "rejected", "error", "timeout", "completed"}:
            self.pending = None
            print("Puedes enviar otro pedido.", flush=True)


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = PersonDemo()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        rclpy.try_shutdown()

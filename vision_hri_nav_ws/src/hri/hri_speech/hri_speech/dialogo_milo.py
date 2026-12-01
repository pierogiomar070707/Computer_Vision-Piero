"""Interpreta las frases en inglés de la prueba de voz de Milo."""
import json
import re

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from hri_orchestrator.conectores import cargar_yaml


def interpretar_invitado(texto):
    nombre = re.search(r"\b(?:my name is|i am|i'm)\s+([a-z]+)", texto, re.I)
    bebida = re.search(
        r"\b(?:my (?:favorite|favourite) drink is|i (?:like|prefer))\s+(.+)",
        texto, re.I,
    )
    return {
        "nombre": nombre[1].capitalize() if nombre else None,
        "bebida": bebida[1].strip(" .!?") if bebida else None,
    }


def interpretar_pedido(texto, nombres):
    texto = " ".join(re.findall(r"[a-z0-9]+", texto.lower()))
    if not re.match(r"^(?:can you |could you |please )?(?:bring|get|give|fetch)\b", texto):
        return {"objeto": None, "lugar": None}
    pedido, separador, ubicacion = re.split(
        r"\b(from|at|in|on)\b", texto, maxsplit=1
    ) if re.search(r"\b(from|at|in|on)\b", texto) else (texto, "", "")
    objeto = next((alias for alias in sorted(nombres["objetos"], key=len, reverse=True)
                   if re.search(rf"\b{re.escape(alias)}\b", pedido)), None)
    lugar = re.sub(r"^the\s+", "", ubicacion.strip()).removesuffix(" please")
    return {"objeto": objeto, "lugar": lugar if separador else None}


class DialogoMilo(Node):
    def __init__(self):
        super().__init__("dialogo_milo")
        nombres = cargar_yaml("nombres.yaml")
        for servicio, interpretar in (
            ("llm", interpretar_invitado),
            ("bert", lambda texto: interpretar_pedido(texto, nombres)),
        ):
            canal = f"/hri/{servicio}"
            salida = self.create_publisher(String, f"{canal}/salida", 10)
            self.create_subscription(
                String, f"{canal}/entrada",
                lambda msg, fn=interpretar, pub=salida: self.responder(msg, fn, pub), 10,
            )
        self.get_logger().info("Diálogo de voz listo")

    def responder(self, msg, interpretar, salida):
        resultado = interpretar(msg.data)
        self.get_logger().info(f"Interpretado: {resultado}")
        salida.publish(String(data=json.dumps(resultado)))


def main():
    rclpy.init()
    node = DialogoMilo()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()

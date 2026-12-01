"""Envía las respuestas del dos invitados en la prueba de simulación."""
import os
import json
import time

import rclpy
from rclpy.action import ActionClient
from nav2_msgs.action import NavigateToPose
from std_msgs.msg import Bool, String


def main():
    rclpy.init()
    node = rclpy.create_node("pedido_prueba_milo")
    try:
        inicio = node.create_publisher(Bool, "/orquestador/iniciar", 10)
        texto = node.create_publisher(String, "/hri/speech_text", 10)
        llm = node.create_publisher(String, "/hri/llm/salida", 10)
        bert = node.create_publisher(String, "/hri/bert/salida", 10)
        nav = ActionClient(node, NavigateToPose, "/navigate_to_pose")
        registros = {
            "My name is Alex and my favorite drink is water": {"nombre": "Alex", "bebida": "water"},
            "My name is Sam and my favorite drink is tea": {"nombre": "Sam", "bebida": "tea"},
        }
        pedidos = {
            "Bring me the cup from the dining table": {"objeto": "cup", "lugar": "dining table"},
            "Bring me the bowl from the dining table": {"objeto": "bowl", "lugar": "dining table"},
        }
        objetivo = 1 if os.getenv("MILO_SOLO_PRIMERO") == "1" else 2
        if os.getenv("MILO_VISION_REAL") == "1":
            pedidos = {
                "Bring me the spoon from the dining table": {"objeto": "spoon", "lugar": "dining table"},
                "Bring me the bowl from the dining table": {"objeto": "bowl", "lugar": "dining table"},
            }
        respuestas = {"libre": iter(registros), "orden": iter(pedidos)}
        entregas = set()
        fallo = []

        def escuchar(msg):
            turno = respuestas.get(msg.data)
            frase = next(turno, None) if turno is not None else None
            if frase:
                texto.publish(String(data=frase))
                print(f"Enviado por texto: {frase}", flush=True)

        def responder(msg, publicador, datos):
            respuesta = datos.get(msg.data)
            if respuesta is not None:
                publicador.publish(String(data=json.dumps(respuesta)))

        def observar(msg):
            print(f"Milo: {msg.data}", flush=True)
            for invitado in ("invitado_1", "invitado_2"):
                if msg.data == f"orden terminada para {invitado}":
                    entregas.add(invitado)
            if msg.data.startswith((
                "reto detenido:", "no llego a ", "no se entendio la orden",
                "entrega sin confirmar",
            )) or msg.data == "reto terminado" and len(entregas) != objetivo:
                fallo.append(msg.data)

        node.create_subscription(String, "/hri/escuchar", escuchar, 10)
        node.create_subscription(String, "/orquestador/estado", observar, 10)
        node.create_subscription(
            String, "/hri/llm/entrada", lambda msg: responder(msg, llm, registros), 10,
        )
        node.create_subscription(
            String, "/hri/bert/entrada", lambda msg: responder(msg, bert, pedidos), 10,
        )

        limite = time.monotonic() + 10
        while time.monotonic() < limite:
            if all(pub.get_subscription_count() for pub in (inicio, texto, llm, bert)) and nav.server_is_ready():
                break
            rclpy.spin_once(node, timeout_sec=0.2)
        else:
            print("PENDIENTE: comprueba que Nav2 y el orquestador estén activos.")
            return 1

        print("Iniciando el pedido de prueba. Mira el movimiento de Milo en RViz.", flush=True)
        inicio.publish(Bool(data=True))
        limite = time.monotonic() + 900
        while not fallo and len(entregas) < objetivo and time.monotonic() < limite:
            rclpy.spin_once(node, timeout_sec=0.5)
        if not fallo and len(entregas) == objetivo:
            print(f"LISTO: entregas confirmadas por el orquestador: {len(entregas)}/{objetivo}.")
            return 0
        print("PRUEBA INCOMPLETA: genera el reporte antes de repetir.")
        return 1
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    raise SystemExit(main())

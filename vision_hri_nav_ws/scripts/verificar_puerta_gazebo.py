"""Comprueba localización y ruta de la casa de Milo antes de iniciar el reto."""
import math
import subprocess
import time
from pathlib import Path

import rclpy
import yaml
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.action import ComputePathToPose
from rclpy.action import ActionClient
from rclpy.duration import Duration
from rclpy.time import Time
from tf2_ros import Buffer, TransformException, TransformListener


def comprobar():
    rclpy.init()
    node = rclpy.create_node('verificar_puerta_gazebo')
    tf = Buffer()
    listener = TransformListener(tf, node)
    inicial = node.create_publisher(PoseWithCovarianceStamped, '/initialpose', 10)
    plan = ActionClient(node, ComputePathToPose, '/compute_path_to_pose')
    salida = subprocess.check_output(
        ['gz', 'model', '-m', 'andesrobot', '-p'], text=True, timeout=6)
    x, y, _, _, _, yaw = map(float, salida.split())
    pose = PoseWithCovarianceStamped()
    pose.header.frame_id = 'map'
    pose.pose.pose.position.x, pose.pose.pose.position.y = x, y
    q = pose.pose.pose.orientation
    q.z, q.w = math.sin(yaw / 2), math.cos(yaw / 2)
    enviado = False
    fin = time.monotonic() + 12
    while time.monotonic() < fin:
        rclpy.spin_once(node, timeout_sec=0.2)
        try:
            t = tf.lookup_transform('map', 'base_footprint', Time()).transform
        except TransformException:
            continue
        r = t.rotation
        angulo = math.atan2(2*(r.w*r.z+r.x*r.y), 1-2*(r.y*r.y+r.z*r.z))
        if math.hypot(t.translation.x-x, t.translation.y-y) < 0.25 and math.cos(angulo-yaw) > math.cos(0.25):
            break
        if not enviado and inicial.get_subscription_count():
            print('Ajustando AMCL a la posición actual de Milo en Gazebo.', flush=True)
            inicial.publish(pose)
            enviado = True
    else:
        raise RuntimeError('AMCL y Gazebo no coinciden. Comprueba el reloj y la pose en RViz.')
    destino = yaml.safe_load(Path('/tmp/milo-lugares-prueba.yaml').read_text())['puerta_sim']
    goal = ComputePathToPose.Goal()
    goal.goal.header.frame_id = 'map'
    goal.goal.pose.position.x = float(destino['x'])
    goal.goal.pose.position.y = float(destino['y'])
    goal.goal.pose.orientation.w = 1.
    if not plan.wait_for_server(timeout_sec=5):
        raise RuntimeError('El planificador todavía no está disponible.')
    def esperar(futuro):
        rclpy.spin_until_future_complete(node, futuro, timeout_sec=10)
        if not futuro.done():
            raise RuntimeError('Nav2 no respondió a tiempo.')
        return futuro.result()
    resultado = esperar(plan.send_goal_async(goal))
    if not resultado.accepted:
        raise RuntimeError('Nav2 rechazó la planificación.')
    respuesta = esperar(resultado.get_result_async())
    if respuesta.status != 4 or not respuesta.result.path.poses:
        raise RuntimeError('Nav2 no encontró un camino hasta puerta_sim.')
    print('LISTO: Milo está localizado y Nav2 encontró camino a la puerta.')


if __name__ == '__main__':
    try:
        comprobar()
    except (RuntimeError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f'PENDIENTE: {error}')

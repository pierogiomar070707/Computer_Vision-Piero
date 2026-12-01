import threading
from functools import partial

import rclpy
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import Bool
from std_srvs.srv import SetBool

from hri_orchestrator.conectores import Conectores, cargar_yaml


class TaskOrchestratorNode(Node):

    def __init__(self):
        super().__init__('task_orchestrator_node')
        self.declare_parameter('carpeta_config', '')
        self.declare_parameter('esperar_timbre', True)
        self.declare_parameter('waypoint_puerta', '')
        self.declare_parameter('intentos', 3)
        self.declare_parameter('barrido_vision', False)
        self.declare_parameter('solo_primer_invitado', False)
        self.declare_parameter('auto_iniciar', False)
        carpeta = self.get_parameter('carpeta_config').value or None
        self.frases = cargar_yaml('frases.yaml', carpeta)
        self.nombres = cargar_yaml('nombres.yaml', carpeta)
        self.c = Conectores(self, carpeta=carpeta)
        self.invitados = {}
        self.corriendo = threading.Lock()
        self.create_subscription(Bool, '/orquestador/iniciar', self.on_iniciar, 10)
        self.create_service(SetBool, '/orquestador/iniciar_ronda', self.on_ronda)
        self.get_logger().info('task_orchestrator_node listo: /orquestador/iniciar true para empezar el reto')
        if self.get_parameter('auto_iniciar').value:
            self.iniciar()

    def on_iniciar(self, msg):
        if msg.data:
            self.iniciar()

    def on_ronda(self, solicitud, respuesta):
        respuesta.success = self.iniciar(solicitud.data)
        respuesta.message = 'Ronda aceptada' if respuesta.success else 'Ya hay un reto en curso'
        return respuesta

    def iniciar(self, solo_primero=None):
        if not self.corriendo.acquire(blocking=False):
            self.get_logger().warn('el reto ya esta corriendo')
            return False
        if solo_primero is None:
            solo_primero = self.get_parameter('solo_primer_invitado').value
        threading.Thread(target=self.correr, args=(solo_primero,), daemon=True).start()
        return True

    def correr(self, solo_primero):
        try:
            self.secuencia(solo_primero)
        except Exception as error:
            self.get_logger().error(f'el reto se detuvo: {error}')
        finally:
            self.corriendo.release()

    def estado(self, texto):
        self.get_logger().info(f'[estado] {texto}')
        self.c.estado.enviar(texto)

    def decir(self, clave, **datos):
        texto = self.frases[clave].format(**datos)
        self.get_logger().info(f'[robot] {texto}')
        self.c.hri.decir(texto)

    def ir(self, lugar):
        waypoint = self.nombres['lugares_reto'].get(lugar, lugar)
        if lugar == 'puerta':
            waypoint = self.get_parameter('waypoint_puerta').value or waypoint
        self.estado(f'yendo a {lugar} ({waypoint})')
        llego = self.c.nav.ir_a(waypoint)
        self.estado(f'llego a {lugar}' if llego else f'no llego a {lugar}')
        return llego

    def registrar_invitado(self, invitado):
        self.decir('saludo')
        datos = {'nombre': None, 'bebida': None}
        for intento in range(self.get_parameter('intentos').value):
            self.decir('preguntar' if intento == 0 else 'repetir')
            texto = self.c.hri.escuchar('libre')
            self.get_logger().info(f'[invitado] "{texto}"')
            if not texto:
                continue
            r = self.c.hri.interpretar_invitado(texto)
            datos['nombre'] = r.get('nombre') or datos['nombre']
            datos['bebida'] = r.get('bebida') or datos['bebida']
            if datos['nombre'] and datos['bebida']:
                break
        self.invitados[invitado] = datos
        nombre = datos['nombre'] or invitado
        self.decir('mirar_camara')
        self.estado(f'CAMARA: muestra el rostro de {invitado} para registrar a {nombre}')
        if not self.c.vision.registrar_persona(invitado, nombre=nombre):
            self.estado(f'reto detenido: Vision no confirmo el registro de {invitado}')
            return False
        self.estado(f'{invitado} listo: {datos}')
        self.decir('registrado', nombre=datos['nombre'] or 'friend')
        return True

    def recibir_invitado(self, invitado):
        if self.get_parameter('esperar_timbre').value:
            self.estado('esperando el timbre')
            self.c.hri.esperar_timbre()
            self.estado('timbre detectado')
        if not self.ir('puerta'):
            self.estado(f'reto detenido: no se pudo llegar a la puerta para {invitado}')
            return False
        if not self.registrar_invitado(invitado):
            return False
        self.decir('vamos_sofa')
        if not self.ir('sofa'):
            self.estado(f'reto detenido: no se pudo llegar al sofa con {invitado}')
            return False
        return True

    def entender_orden(self, nombre):
        pregunta = 'pedir_orden'
        while rclpy.ok():
            self.decir(pregunta, nombre=nombre)
            pregunta = 'repetir_orden'
            texto = self.c.hri.escuchar('orden')
            self.get_logger().info(f'[invitado] "{texto}"')
            if not texto:
                continue
            r = self.c.hri.interpretar_orden(texto)
            objeto, lugar = r.get('objeto'), r.get('lugar')
            if not objeto:
                continue
            clase = self.nombres['objetos'].get(objeto.lower())
            if clase is None:
                self.decir('objeto_desconocido', objeto=objeto)
                continue
            if lugar:
                waypoint = self.nombres['lugares'].get(lugar.lower(), lugar.lower().replace(' ', '_'))
            else:
                waypoint = self.nombres.get('ubicacion_objetos', {}).get(clase)
                if waypoint is None:
                    continue
                lugar = waypoint.replace('_', ' ')
            if waypoint not in self.c.nav.waypoints:
                self.decir('lugar_desconocido', lugar=lugar)
                continue
            return {'objeto': objeto, 'clase': clase, 'lugar': lugar, 'waypoint': waypoint}
        return None

    def traer_objeto(self, invitado):
        nombre = self.invitados.get(invitado, {}).get('nombre') or 'friend'
        orden = self.entender_orden(nombre)
        if orden is None:
            self.estado(f'no se entendio la orden de {invitado}')
            return False
        self.estado(f'orden de {invitado}: {orden}')
        self.decir('voy_por', objeto=orden['objeto'], lugar=orden['lugar'])
        if not self.ir(orden['waypoint']):
            return False
        barrido = self.c.nav.esperar_en_giro if self.get_parameter('barrido_vision').value else None
        self.estado(f"CAMARA: muestra el objeto {orden['clase']}")
        if not self.c.vision.buscar_objeto(orden['clase'], barrido=barrido):
            self.estado("reto detenido: " + f'Vision no confirmo {orden["clase"]}')
            return False
        self.estado(f'agarrando {orden["clase"]}')
        if not self.c.garra.agarrar(orden['clase']):
            self.estado("reto detenido: " + 'Garra no confirmo que tiene el objeto')
            return False
        if not self.ir('sala'):
            return False
        self.estado(f'CAMARA: centra el rostro de {nombre} ({invitado}) para confirmar la entrega')
        barrido_persona = partial(barrido, persona=True) if barrido is not None else None
        if not self.c.vision.esperar_persona_al_frente(invitado, barrido=barrido_persona):
            self.estado("reto detenido: " + f'Vision no confirmo que {invitado} esta al frente')
            return False
        self.decir('aqui_esta', nombre=nombre, objeto=orden['objeto'])
        entregado = self.c.garra.entregar()
        self.estado(f'orden terminada para {invitado}' if entregado else f'entrega sin confirmar para {invitado}')
        return entregado

    def presentar(self):
        ids = list(self.invitados)
        if len(ids) < 2:
            return
        lados = self.c.vision.personas_en_sofa()
        for actual, otro in ((ids[0], ids[1]), (ids[1], ids[0])):
            self.estado(f'presentando {otro} a {actual} ({lados.get(actual, "lado desconocido")})')
            self.decir('presentar',
                       nombre_a=self.invitados[actual]['nombre'] or 'friend',
                       nombre_b=self.invitados[otro]['nombre'] or 'our guest',
                       bebida_b=self.invitados[otro]['bebida'] or 'unknown')

    def recibir_bolsa(self):
        self.decir('pedir_bolsa')
        self.estado('CAMARA: muestra la bolsa (bag)')
        if not self.c.vision.buscar_objeto('bag'):
            self.estado('reto detenido: Vision no confirmo la bolsa')
            return False
        self.decir('bolsa_seguridad')
        if not self.c.garra.proceder():
            self.estado('reto detenido: Garra no confirmo la bolsa')
            return False
        self.estado('bolsa recibida')
        return True

    def secuencia(self, solo_primero):
        self.invitados.clear()
        self.estado('inicio del reto')
        for invitado in ('invitado_1', 'invitado_2'):
            if not self.recibir_invitado(invitado):
                return
            if not self.traer_objeto(invitado):
                return
            if solo_primero:
                self.estado('reto terminado')
                return
        self.presentar()
        if not self.recibir_bolsa():
            return
        self.decir('terminado')
        self.estado('reto terminado')


def main(args=None):
    rclpy.init(args=args)
    node = TaskOrchestratorNode()
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()

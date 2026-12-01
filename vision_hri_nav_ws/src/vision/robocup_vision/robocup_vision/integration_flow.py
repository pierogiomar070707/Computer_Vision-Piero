"""Estado de la demo A→B. No simula detecciones, navegación ni agarre exitosos."""
import math
import shlex
import time
from uuid import uuid4

from .person_demo import parse_timeout
from .search_demo import parse_search_command


HELP = """Demo A→B · Un solo orquestador, una cámara frontal
1. registrar Piero --timeout 60
   O bien: registrar_id invitado_1 Piero --timeout 60 (mismo registro, ID explícito).
2. Espera registered. Escribe llegada para CONFIRMAR A MANO la llegada a sala.
3. buscar spoon --timeout 60  (0 = sin límite para B).
4. Espera found: se muestra persona + objeto, SIN simular agarre ni entrega.
5. agarrado       Confirma A MANO el agarre (no ejecuta la garra).
6. regreso_sala   Confirma A MANO que Navegación regresó.
7. localizar_destinatario --timeout 90   Busca al ID original entre varios rostros.
8. detenido       Confirma A MANO la parada, solo con objetivo reconocido reciente.
Pedidos de varios invitados:
  pedido invitado_1 bottle    Emula el pedido de HRI para ese ID.
  siguiente                    Después de llegada, busca el primer pedido pendiente.
  entregado                    Confirma la entrega A MANO después de detenido.
  descartar                    Retira el primer pedido pendiente si no está en curso.
Controles:
  cancelar       Cancela A/B activo; espera confirmación antes de otro pedido.
  barrido_fin    Solo durante B: simula fin de giro y pide cancelación.
  reconocer actual --timeout 90
  reconocer actual --continuo --timeout 90
  reconocer Piero --continuo --timeout 60
  reconocer Piero Ivan --continuo --timeout 60
  reconocer Aleja, Ivan, Piero Ivan --continuo --timeout 60
  buscar spoon --continuo --timeout 60 --confidence 0.35
  estado         Muestra etapa, persona e IDs.
  ayuda          Muestra esta guía.
Sin --timeout se usan los plazos de arranque de esta demo (60/90/0 s).
Llegada y barrido son manuales: esta demo no envía órdenes a Navegación/Garra.
"""


class IntegrationFlow:
    def __init__(self, registration_timeout=60.0, recognition_timeout=90.0,
                 search_timeout=0.0, recipient_timeout=90.0, observation_timeout=2.0, clock=None, *, allow_orders_before_arrival=True):
        self.defaults = dict(register=registration_timeout, recognize=recognition_timeout,
                             search=search_timeout, locate=recipient_timeout)
        self.clock = clock or time.monotonic
        self.observation_timeout = observation_timeout
        self.allow_orders_before_arrival = allow_orders_before_arrival
        self.people = {}
        self.orders = []
        self.active_order = None
        self.last_delivery = None
        self.stage = "idle"
        self.person = None
        self.mission_id = None
        self.room_confirmed = False
        self.pending = None
        self.last_search = None
        self.observation = None
        self.manual_grasp_confirmed = self.manual_return_confirmed = False
        self.recipient_stop_requested = self.recipient_stop_confirmed = False
        self.recipient_observed_at = None
        self.recipient_event = None
        self.recipient_event_seq = 0
        self.last_recipient_result = None

    def snapshot(self):
        return dict(stage=self.stage, mission_id=self.mission_id, person=self.person,
                    manual_room_confirmed=self.room_confirmed, pending=self.pending,
                    last_search=self.last_search, observation=self.observation,
                    manual_grasp_confirmed=self.manual_grasp_confirmed,
                    manual_return_confirmed=self.manual_return_confirmed,
                    recipient_stop_requested=self.recipient_stop_requested,
                    recipient_stop_confirmed=self.recipient_stop_confirmed,
                    recipient_event=self.recipient_event, last_recipient_result=self.last_recipient_result,
                    people=list(self.people.values()), orders=self.orders,
                    active_order=self.active_order, last_delivery=self.last_delivery,
                    allow_orders_before_arrival=self.allow_orders_before_arrival,
                    scope="vision_only", navigation="manual_simulation",
                    grasp="not_executed", delivery="not_executed")

    def command(self, line, connected=("A", "B")):
        words = shlex.split(line)
        if not words:
            return None
        command = words[0].lower()
        if command in ("ayuda", "estado"):
            if len(words) != 1:
                raise ValueError("Usa ayuda o estado sin argumentos")
            return None
        if command == "pedido":
            if len(words) != 3 or not words[2].strip():
                raise ValueError("Usa pedido ID CLASE, por ejemplo pedido invitado_1 bottle")
            if not self.room_confirmed and not self.allow_orders_before_arrival:
                raise ValueError("Primero confirma llegada para tomar pedidos")
            person = self.people.get(words[1])
            if person is None:
                raise ValueError("Registra primero ese ID")
            self.orders.append(dict(order_id=uuid4().hex, person=dict(person),
                                    class_name=words[2].strip().lower()))
            return None
        if command == "entregado":
            self.expire_observation()
            if (len(words) != 1 or not self.active_order or not self.pending
                    or self.pending["request"]["action"] != "locate"
                    or self.pending["cancel_requested"] or not self.recipient_stop_confirmed):
                raise ValueError("entregado requiere localizar y confirmar detenido para el pedido activo")
            module, request = self.command("cancelar", connected)
            self.pending["delivery_confirmed"] = True
            return module, request
        if command == "detenido":
            self.expire_observation()
            if (len(words) != 1 or not self.pending or self.pending["request"]["action"] != "locate"
                    or self.pending["cancel_requested"] or not self.recipient_stop_requested
                    or not self.observation or self.observation.get("observation_state") != "recognized"
                    or self.recipient_stop_confirmed):
                raise ValueError("detenido requiere localización activa y objetivo confirmado reciente")
            self.recipient_stop_confirmed = True
            self.stage = "recipient_stopped"
            self.recipient_event_emit("stopped_manual", "operator_confirmation")
            return None
        if command in ("cancelar", "barrido_fin"):
            if len(words) != 1 or self.pending is None:
                raise ValueError("No hay pedido activo para cancelar")
            if command == "barrido_fin" and self.pending["module"] != "B":
                raise ValueError("barrido_fin solo aplica a una búsqueda B activa")
            if self.pending["cancel_requested"]:
                raise ValueError("Cancelación ya enviada; espera el resultado ROS")
            module = self.pending["module"]
            if module not in connected:
                raise ValueError(f"{module} no está conectado; no se confirmó cancelación")
            self.pending["cancel_requested"] = True
            self.pending["cancel_reason"] = command
            return module, dict(request_id=self.pending["request"]["request_id"], action="cancel")
        if self.pending:
            raise ValueError("Hay una operación activa. Espera o escribe cancelar")
        if command == "descartar":
            if len(words) != 1 or self.active_order or not self.orders:
                raise ValueError("descartar requiere un pedido pendiente y ninguna entrega activa")
            self.orders.pop(0)
            return None
        if command == "llegada":
            if len(words) != 1 or self.stage != "waiting_room":
                raise ValueError("llegada solo se confirma después de registered")
            self.room_confirmed = True
            self.stage = "ready_search"
            return None
        if command == "agarrado":
            if (len(words) != 1 or self.stage != "completed" or not self.last_search
                    or self.last_search["result"]["status"] != "found"):
                raise ValueError("agarrado solo se confirma después de found de B")
            self.manual_grasp_confirmed = True
            self.manual_return_confirmed = False
            self.stage = "waiting_return"
            return None
        if command == "regreso_sala":
            if len(words) != 1 or self.stage != "waiting_return" or not self.manual_grasp_confirmed:
                raise ValueError("Primero confirma agarrado; después regreso_sala")
            self.manual_return_confirmed = True
            self.stage = "ready_recipient"
            return None
        queued_order = None
        if command == "siguiente":
            if (len(words) != 1 or not self.room_confirmed or self.stage != "ready_search"
                    or self.active_order or not self.orders):
                raise ValueError("siguiente requiere llegada, un pedido en cola y ninguna entrega activa")
            queued_order = self.orders[0]
            words = ["buscar", queued_order["class_name"]]
            command = "buscar"
        if self.active_order and command in ("registrar", "registrar_id"):
            raise ValueError("Termina la entrega activa antes de registrar otra persona")
        continuous = "--continuo" in words
        if continuous:
            if command not in ("reconocer", "buscar") or words.count("--continuo") != 1:
                raise ValueError("--continuo solo aplica a reconocer o buscar")
            words = [word for word in words if word != "--continuo"]
        if command == "localizar_destinatario":
            if (self.stage != "ready_recipient" or not self.manual_grasp_confirmed
                    or not self.manual_return_confirmed or not self.person):
                raise ValueError("Para localizar: found B → agarrado → regreso_sala")
            parse_words = ["localizar"]+words[1:]
            parse_words, timeout = parse_timeout(parse_words)
            if len(parse_words) != 1:
                raise ValueError("Usa localizar_destinatario --timeout 90; el ID se toma del pedido original")
            module, continuous = "A", True
            request = dict(request_id=uuid4().hex, action="locate",
                person_id=self.person["person_id"], person_name="", continuous=True,
                timeout_sec=timeout if timeout is not None else self.defaults["locate"])
        elif command in ("registrar", "registrar_id", "reconocer"):
            words, timeout = parse_timeout(words)
            if command == "registrar" and len(words) >= 2:
                pid, name, action = "persona_"+uuid4().hex[:12], " ".join(words[1:]), "register"
            elif command == "registrar_id" and len(words) >= 2:
                pid, name, action = words[1], " ".join(words[2:]), "register"
            elif command == "reconocer":
                target = " ".join(words[1:])
                if not target or target in ("actual", "ultimo"):
                    if self.person is None:
                        raise ValueError("Registra primero o escribe el nombre registrado")
                    pid, name = self.person["person_id"], ""
                elif self.person and target == self.person["person_id"]:
                    pid, name = target, ""
                else:
                    pid, name = "", target
                action = "recognize"
            else:
                raise ValueError("Usa registrar NOMBRE, registrar_id ID [NOMBRE] o reconocer NOMBRE")
            module = "A"
            request = dict(request_id=uuid4().hex, action=action, person_id=pid,
                           person_name=name, timeout_sec=timeout if timeout is not None else self.defaults[action])
            if action == "recognize" and "," in name:
                names = [item.strip() for item in name.split(",")]
                if not continuous or not all(names):
                    raise ValueError("Usa reconocer Nombre 1, Nombre 2 --continuo --timeout 60")
                request["person_names"] = names
                request["person_name"] = ""
            if continuous:
                request["continuous"] = True
        elif command == "buscar":
            if not continuous and not queued_order and (self.orders or self.active_order):
                raise ValueError("Usa siguiente para atender la cola de pedidos")
            if not continuous and (self.stage not in ("ready_search", "completed") or not self.room_confirmed):
                raise ValueError("Para buscar: completa registro y confirma llegada primero")
            confidence = None
            if "--confidence" in words:
                index = words.index("--confidence")
                try:
                    confidence = float(words[index + 1])
                except (ValueError, IndexError) as exc:
                    raise ValueError("--confidence requiere un número entre 0 y 1") from exc
                if words.count("--confidence") != 1 or not math.isfinite(confidence) or not 0 <= confidence <= 1:
                    raise ValueError("--confidence requiere un número entre 0 y 1")
                del words[index:index + 2]
            _, target, timeout = parse_search_command(shlex.join(words))
            module = "B"
            request = dict(request_id=uuid4().hex, action="search", class_name=target,
                           timeout_sec=timeout if timeout is not None else self.defaults["search"])
            if continuous:
                request["continuous"] = True
            if confidence is not None:
                request["confidence"] = confidence
        else:
            raise ValueError("Comando desconocido. Escribe ayuda")
        if module not in connected:
            raise ValueError(f"Módulo {module} todavía no está conectado; repite cuando esté listo")
        if queued_order:
            self.active_order = queued_order
            self.person = dict(queued_order["person"])
            self.mission_id = queued_order["order_id"]
            self.last_search = None
            self.manual_grasp_confirmed = self.manual_return_confirmed = False
            self.recipient_stop_requested = self.recipient_stop_confirmed = False
        self.pending = dict(module=module, request=request, resume_stage=self.stage,
                            cancel_requested=False, cancel_reason=None, accepted=False)
        self.stage = ("registering" if request["action"] == "register" else
                      "locating_recipient" if request["action"] == "locate" else
                      "observing" if continuous else "recognizing" if module == "A" else "searching")
        self.observation = None
        if request["action"] == "locate":
            self.recipient_observed_at = self.clock()
            self.recipient_stop_requested = self.recipient_stop_confirmed = False
        return module, request

    def recipient_event_emit(self, kind, reason):
        self.recipient_event_seq += 1
        self.recipient_event = dict(sequence=self.recipient_event_seq, kind=kind, reason=reason,
            mission_id=self.mission_id, person_id=self.person["person_id"],
            request_id=self.pending["request"]["request_id"] if self.pending else None,
            observation=self.observation, simulation=True, motion_command_sent=False,
            grasp="not_executed", delivery="not_executed")

    def invalidate_recipient(self, reason):
        had_target = self.recipient_stop_requested or self.recipient_stop_confirmed
        self.recipient_stop_requested = self.recipient_stop_confirmed = False
        self.stage = "locating_recipient"
        if had_target:
            self.recipient_event_emit("target_lost", reason)

    def expire_observation(self):
        if (self.pending and self.pending["request"]["action"] == "locate"
                and self.recipient_observed_at is not None
                and self.clock()-self.recipient_observed_at >= self.observation_timeout
                and (self.observation is None or self.observation.get("observation_state") != "stale")):
            self.observation = dict(observation_state="stale")
            self.invalidate_recipient("observation_stale")
            return True
        return False

    def result(self, module, result):
        if self.pending is None or module != self.pending["module"] or not isinstance(result, dict):
            return False
        request = self.pending["request"]
        if result.get("request_id") != request["request_id"] or result.get("action") != request["action"]:
            return False
        identity_key = "person_id" if module == "A" else "class_name"
        by_name = request["action"] == "recognize" and not request["person_id"]
        if "person_names" in request:
            if result.get("person_names") != request["person_names"]:
                return False
        elif by_name:
            result_name = result.get("person_name")
            if not isinstance(result_name, str) or (
                " ".join(result_name.split()).casefold() != " ".join(request["person_name"].split()).casefold()
            ):
                return False
        elif result.get(identity_key) != request[identity_key]:
            return False
        status = result.get("status")
        operation = request["action"]
        continuous = request.get("continuous", False)
        if status in ("registering", "searching"):
            expected = "registering" if operation == "register" else "searching"
            if status != expected:
                return False
            self.pending["accepted"] = True
            return True
        if status == "observation" and continuous:
            self.observation = dict(result)
            if operation == "locate":
                self.recipient_observed_at = self.clock()
                if self.pending["cancel_requested"]:
                    self.invalidate_recipient("cancel_requested")
                elif result.get("observation_state") == "recognized" and all(
                        key in result for key in ("bbox", "center", "image_size", "horizontal_offset", "stamp")):
                    if not self.recipient_stop_requested:
                        self.recipient_stop_requested = True
                        self.stage = "recipient_visible"
                        self.recipient_event_emit("stop_requested", "target_confirmed")
                else:
                    self.invalidate_recipient(result.get("reason", "target_unconfirmed"))
            return True
        if status in ("registered", "found", "completed"):
            expected = "registered" if operation == "register" else "completed" if continuous else "found"
            if status != expected:
                return False
        elif status not in ("cancelled", "timeout", "error", "rejected"):
            return False
        if operation == "locate":
            self.last_recipient_result = dict(result)
            self.observation = None
            self.recipient_event_emit("location_ended", status)
            self.recipient_stop_requested = self.recipient_stop_confirmed = False
        pending, self.pending = self.pending, None
        self.observation = None
        if operation == "register" and status == "registered":
            name = result.get("person_name", request["person_name"])
            self.person = dict(person_id=request["person_id"], person_name=name)
            self.people[self.person["person_id"]] = dict(self.person)
            self.mission_id = uuid4().hex
            self.room_confirmed = False
            self.last_search = None
            self.manual_grasp_confirmed = self.manual_return_confirmed = False
            self.recipient_stop_requested = self.recipient_stop_confirmed = False
            self.recipient_event = self.last_recipient_result = None
            self.stage = "waiting_room"
        elif module == "B" and not continuous:
            self.last_search = dict(mission_id=self.mission_id, person=dict(self.person),
                request_id=request["request_id"], class_name=request["class_name"],
                result=dict(result), cancel_reason=pending["cancel_reason"],
                scope="vision_only", navigation="manual_simulation",
                grasp="not_executed", delivery="not_executed")
            self.stage = "completed" if status == "found" else "ready_search"
            if status != "found":
                self.active_order = None
        elif operation == "locate":
            if pending.get("delivery_confirmed"):
                self.last_delivery = dict(self.orders.pop(0), status="confirmed_manual")
                self.active_order = None
                self.manual_grasp_confirmed = self.manual_return_confirmed = False
                self.stage = "ready_search"
            else:
                self.stage = "ready_recipient"
        else:
            self.stage = pending["resume_stage"]
        return True

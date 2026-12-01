import unittest

from robocup_vision.integration_flow import IntegrationFlow


def reply(flow, status, **details):
    return dict(flow.pending["request"], status=status, **details)


class IntegrationFlowTests(unittest.TestCase):
    def recipient_ready(self):
        flow = self.ready()
        flow.command("buscar spoon")
        flow.result("B", reply(flow, "found"))
        flow.command("agarrado")
        flow.command("regreso_sala")
        return flow

    def location_reply(self, flow, state="recognized"):
        return reply(flow, "observation", observation_state=state, bbox=[10,10,60,80],
                     center=[35,45], horizontal_offset=-.5, image_size=dict(width=160,height=120),
                     stamp=dict(sec=1,nanosec=0))

    def ready(self):
        flow = IntegrationFlow()
        flow.command("registrar_id invitado_1 Piero --timeout 60")
        flow.result("A", reply(flow, "registered"))
        flow.command("llegada")
        return flow

    def test_sequence_requires_real_register_result_and_manual_arrival(self):
        flow = IntegrationFlow()
        for command in ("buscar spoon", "llegada"):
            with self.assertRaises(ValueError):
                flow.command(command)
        _, request = flow.command("registrar_id invitado_1 Piero --timeout 60")
        registration_id = request["request_id"]
        flow.result("A", reply(flow, "registering"))
        self.assertEqual(flow.stage, "registering")
        with self.assertRaises(ValueError):
            flow.command("llegada")
        flow.result("A", reply(flow, "registered"))
        self.assertEqual(flow.stage, "waiting_room")
        with self.assertRaises(ValueError):
            flow.command("buscar spoon")
        flow.command("llegada")
        module, request = flow.command("buscar spoon --timeout 60")
        self.assertEqual(module, "B")
        self.assertNotEqual(request["request_id"], registration_id)
        flow.result("B", reply(flow, "searching"))
        self.assertIsNotNone(flow.pending)
        flow.result("B", reply(flow, "found"))
        self.assertEqual(flow.stage, "completed")
        self.assertEqual(flow.last_search["person"]["person_id"], "invitado_1")
        self.assertEqual(flow.last_search["class_name"], "spoon")
        self.assertEqual(flow.last_search["grasp"], "not_executed")

    def test_no_subscriber_does_not_change_state(self):
        flow = IntegrationFlow()
        with self.assertRaises(ValueError):
            flow.command("registrar Piero", connected=())
        self.assertIsNone(flow.pending)
        self.assertEqual(flow.stage, "idle")
        flow = self.ready()
        with self.assertRaises(ValueError):
            flow.command("buscar spoon", connected=("A",))
        self.assertEqual(flow.stage, "ready_search")

    def test_registration_failure_blocks_mission_and_allows_retry(self):
        for status in ("timeout", "error", "rejected", "cancelled"):
            flow = IntegrationFlow()
            flow.command("registrar Piero")
            flow.result("A", reply(flow, status))
            self.assertEqual(flow.stage, "idle")
            self.assertIsNone(flow.person)
            with self.assertRaises(ValueError):
                flow.command("buscar spoon")
            flow.command("registrar_id invitado_1 Piero")
            self.assertIsNotNone(flow.pending)

    def test_unrelated_old_and_wrong_operation_results_are_ignored(self):
        flow = self.ready()
        flow.command("buscar spoon")
        valid = reply(flow, "found")
        for changed in (dict(valid, request_id="old"), dict(valid, class_name="bottle"),
                        dict(valid, action="cancel"), dict(valid, status="registered"), []):
            self.assertFalse(flow.result("B", changed))
            self.assertIsNotNone(flow.pending)
        self.assertFalse(flow.result("A", valid))
        self.assertTrue(flow.result("B", valid))
        self.assertFalse(flow.result("B", valid))

    def test_cancellation_waits_for_response_before_retry(self):
        flow = self.ready()
        flow.command("buscar spoon --timeout 0")
        rid = flow.pending["request"]["request_id"]
        module, cancel = flow.command("cancelar")
        self.assertEqual((module, cancel), ("B", dict(request_id=rid, action="cancel")))
        self.assertIsNotNone(flow.pending)
        with self.assertRaises(ValueError):
            flow.command("buscar bottle")
        flow.result("B", reply(flow, "cancelled"))
        self.assertEqual(flow.stage, "ready_search")
        _, request = flow.command("buscar bottle")
        self.assertNotEqual(request["request_id"], rid)

    def test_manual_scan_cancel_can_lose_race_to_found(self):
        flow = self.ready()
        flow.command("buscar spoon")
        flow.command("barrido_fin")
        flow.result("B", reply(flow, "found"))
        self.assertEqual(flow.stage, "completed")
        self.assertEqual(flow.last_search["cancel_reason"], "barrido_fin")
        self.assertFalse(flow.result("B", dict(request_id="late", status="rejected")))

    def test_search_failure_preserves_person_and_room_for_retry(self):
        for status in ("error", "timeout", "rejected", "cancelled"):
            flow = self.ready()
            flow.command("buscar spoon")
            flow.result("B", reply(flow, status))
            self.assertEqual(flow.person["person_id"], "invitado_1")
            self.assertTrue(flow.room_confirmed)
            self.assertEqual(flow.stage, "ready_search")

    def test_continuous_observation_never_finishes_or_advances(self):
        flow = self.ready()
        flow.command("reconocer actual --continuo --timeout 120")
        self.assertEqual(flow.pending["request"]["timeout_sec"], 120)
        self.assertTrue(flow.result("A", reply(flow, "observation", observation_state="recognized")))
        self.assertEqual(flow.stage, "observing")
        with self.assertRaises(ValueError):
            flow.command("buscar spoon")
        self.assertFalse(flow.result("A", reply(flow, "found")))
        flow.result("A", reply(flow, "completed"))
        self.assertEqual(flow.stage, "ready_search")
        self.assertIsNone(flow.observation)

    def test_reregister_success_resets_room_but_failure_preserves_old_mission(self):
        flow = self.ready()
        previous = flow.mission_id
        flow.command("registrar_id invitado_1 Piero")
        flow.result("A", reply(flow, "timeout"))
        self.assertEqual(flow.mission_id, previous)
        self.assertTrue(flow.room_confirmed)
        flow.command("registrar_id invitado_1 Piero")
        flow.result("A", reply(flow, "registered"))
        self.assertNotEqual(flow.mission_id, previous)
        self.assertFalse(flow.room_confirmed)
        self.assertEqual(flow.stage, "waiting_room")

    def test_auto_id_optional_name_defaults_and_same_person_new_object(self):
        flow = IntegrationFlow()
        _, request = flow.command('registrar "Piero Pérez"')
        self.assertTrue(request["person_id"].startswith("persona_"))
        self.assertEqual(request["person_name"], "Piero Pérez")
        self.assertEqual(request["timeout_sec"], 60)
        flow.result("A", reply(flow, "registered"))
        flow.command("llegada")
        _, request = flow.command("buscar spoon")
        self.assertEqual(request["timeout_sec"], 0)
        flow.result("B", reply(flow, "found"))
        flow.command("buscar bottle")
        self.assertEqual(flow.pending["request"]["class_name"], "bottle")

    def test_two_queued_orders_keep_identity_until_manual_delivery(self):
        flow = IntegrationFlow()
        for pid, name in (("guest1", "Piero"), ("guest2", "Ivan")):
            flow.command(f"registrar_id {pid} {name}")
            flow.result("A", reply(flow, "registered"))
        flow.command("pedido guest1 bottle")
        flow.command("pedido guest2 redbull")
        with self.assertRaises(ValueError):
            flow.command("siguiente")
        flow.command("llegada")
        _, first = flow.command("siguiente")
        self.assertEqual(first["class_name"], "bottle")
        self.assertEqual(flow.person["person_id"], "guest1")
        flow.result("B", reply(flow, "timeout"))
        _, retry = flow.command("siguiente")
        self.assertNotEqual(first["request_id"], retry["request_id"])
        self.assertEqual(retry["class_name"], "bottle")
        flow.result("B", reply(flow, "found"))
        self.assertEqual(flow.last_search["person"]["person_id"], "guest1")
        with self.assertRaises(ValueError):
            flow.command("siguiente")
        flow.command("agarrado")
        flow.command("regreso_sala")
        _, locate = flow.command("localizar_destinatario")
        self.assertEqual(locate["person_id"], "guest1")
        with self.assertRaises(ValueError):
            flow.command("entregado")
        flow.result("A", self.location_reply(flow))
        flow.command("detenido")
        _, cancel = flow.command("entregado")
        self.assertEqual(cancel["action"], "cancel")
        self.assertEqual(cancel["request_id"], locate["request_id"])
        flow.result("A", reply(flow, "cancelled"))
        self.assertEqual(flow.last_delivery["person"]["person_id"], "guest1")
        _, second = flow.command("siguiente")
        self.assertEqual(second["class_name"], "redbull")
        self.assertEqual(flow.person["person_id"], "guest2")

    def test_orders_only_after_arrival_when_configured(self):
        flow = IntegrationFlow(allow_orders_before_arrival=False)
        flow.command("registrar_id guest1 Piero")
        flow.result("A", reply(flow, "registered"))
        with self.assertRaisesRegex(ValueError, "llegada"):
            flow.command("pedido guest1 bottle")
        flow.command("llegada")
        flow.command("pedido guest1 bottle")
        self.assertEqual(flow.orders[0]["person"]["person_id"], "guest1")

    def test_continuous_object_experiment_preserves_mission(self):
        flow = self.ready()
        flow.command("buscar spoon")
        flow.result("B", reply(flow, "found"))
        previous = flow.last_search
        _, request = flow.command("buscar bottle --continuo --timeout 60 --confidence .35")
        self.assertEqual(request["confidence"], .35)
        self.assertEqual(request["timeout_sec"], 60)
        self.assertTrue(request["continuous"])
        self.assertTrue(flow.result("B", reply(flow, "observation", observation_state="detected")))
        self.assertTrue(flow.result("B", reply(flow, "completed")))
        self.assertIs(flow.last_search, previous)
        self.assertEqual(flow.stage, "completed")
        IntegrationFlow().command("buscar spoon --continuo --timeout 60")

    def test_invalid_commands_do_not_start_work(self):
        flow = IntegrationFlow()
        for command in ("buscar spoon --continuo --confidence 2", "reconocer actual", "registrar", "barrido_fin",
                        "registrar Piero --timeout 0", "llegada extra", "desconocido"):
            with self.assertRaises(ValueError, msg=command):
                flow.command(command)
            self.assertIsNone(flow.pending)

    def test_recipient_requires_grasp_and_return_and_preserves_original_id(self):
        flow = self.ready()
        for command in ("agarrado", "regreso_sala", "localizar_destinatario"):
            with self.assertRaises(ValueError):
                flow.command(command)
        flow.command("buscar spoon")
        flow.result("B", reply(flow, "found"))
        with self.assertRaises(ValueError):
            flow.command("localizar_destinatario")
        flow.command("agarrado")
        with self.assertRaises(ValueError):
            flow.command("localizar_destinatario")
        flow.command("regreso_sala")
        module, request = flow.command("localizar_destinatario --timeout 120")
        self.assertEqual(module, "A")
        self.assertEqual(request["action"], "locate")
        self.assertEqual(request["person_id"], "invitado_1")
        self.assertEqual(request["timeout_sec"], 120)
        self.assertTrue(request["continuous"])

    def test_recipient_stop_is_manual_not_delivery_and_loss_invalidates_it(self):
        flow = self.recipient_ready()
        flow.command("localizar_destinatario")
        with self.assertRaises(ValueError):
            flow.command("detenido")
        flow.result("A", self.location_reply(flow))
        self.assertEqual(flow.recipient_event["kind"], "stop_requested")
        self.assertFalse(flow.recipient_stop_confirmed)
        flow.command("detenido")
        self.assertEqual(flow.stage, "recipient_stopped")
        self.assertTrue(flow.recipient_stop_confirmed)
        self.assertEqual(flow.snapshot()["delivery"], "not_executed")
        self.assertIsNotNone(flow.pending)
        flow.result("A", self.location_reply(flow, "not_visible"))
        self.assertFalse(flow.recipient_stop_confirmed)
        self.assertEqual(flow.recipient_event["kind"], "target_lost")
        with self.assertRaises(ValueError):
            flow.command("detenido")

    def test_stale_observation_cannot_confirm_stop_and_reacquisition_can(self):
        flow = self.recipient_ready()
        now = [100.0]
        flow.clock = lambda: now[0]
        flow.command("localizar_destinatario")
        flow.result("A", self.location_reply(flow))
        now[0] += 3
        with self.assertRaises(ValueError):
            flow.command("detenido")
        self.assertEqual(flow.observation["observation_state"], "stale")
        flow.result("A", self.location_reply(flow))
        flow.command("detenido")
        self.assertTrue(flow.recipient_stop_confirmed)
        flow.result("A", reply(flow, "completed"))
        self.assertEqual(flow.stage, "ready_recipient")
        self.assertFalse(flow.recipient_stop_confirmed)

    def test_cancelling_location_does_not_request_new_stop(self):
        flow = self.recipient_ready()
        flow.command("localizar_destinatario")
        flow.command("cancelar")
        flow.result("A", self.location_reply(flow))
        self.assertFalse(flow.recipient_stop_requested)
        with self.assertRaises(ValueError):
            flow.command("detenido")
        flow.result("A", reply(flow, "cancelled"))
        self.assertEqual(flow.stage, "ready_recipient")


if __name__ == "__main__":
    unittest.main()

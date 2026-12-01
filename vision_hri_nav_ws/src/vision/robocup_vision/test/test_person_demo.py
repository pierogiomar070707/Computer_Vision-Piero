import json
import shlex
from types import SimpleNamespace
import unittest

from robocup_vision.person_demo import PersonDemo, parse_timeout


class PersonDemoTests(unittest.TestCase):
    def test_alternative_registration_and_custom_recognition_payloads(self):
        sent = []
        peer = SimpleNamespace(pending=None, last_person="invitado_1",
            requests=SimpleNamespace(get_subscription_count=lambda: 1,
                                     publish=lambda msg: sent.append(json.loads(msg.data))))
        PersonDemo.command(peer, shlex.split('registrar "Piero Pérez" --timeout 60'))
        self.assertEqual(sent[-1]["action"], "register")
        self.assertEqual(sent[-1]["person_name"], "Piero Pérez")
        self.assertTrue(sent[-1]["person_id"].startswith("persona_"))
        self.assertEqual(sent[-1]["timeout_sec"], 60.0)
        peer.pending = None
        PersonDemo.command(peer, shlex.split('registrar_id invitado_1 Piero'))
        self.assertEqual(sent[-1]["action"], "register")
        self.assertEqual(sent[-1]["person_id"], "invitado_1")
        self.assertNotIn("timeout_sec", sent[-1])
        peer.pending = None
        PersonDemo.command(peer, shlex.split('reconocer ultimo --timeout 90'))
        self.assertEqual(sent[-1]["action"], "recognize")
        self.assertEqual(sent[-1]["person_id"], "invitado_1")
        self.assertEqual(sent[-1]["timeout_sec"], 90.0)
        peer.pending = None
        PersonDemo.command(peer, shlex.split('reconocer ultimo --continuo --timeout 90'))
        self.assertTrue(sent[-1]["continuous"])
        self.assertEqual(sent[-1]["timeout_sec"], 90.0)
        peer.pending = None
        PersonDemo.command(peer, shlex.split('localizar ultimo --timeout 90'))
        self.assertEqual(sent[-1]["action"], "locate")
        self.assertTrue(sent[-1]["continuous"])

    def test_invalid_timeout_does_not_become_part_of_name(self):
        for line in ('registrar Piero --timeout', 'registrar Piero --timeout nan',
                     'reconocer invitado_1 --timeout -1', 'cancelar --timeout 60',
                     'registrar Piero --timeout 60 extra',
                     'reconocer invitado_1 --timeout 0', 'registrar Piero --timeout abc',
                     'registrar Piero --timeout 60 --timeout 90'):
            with self.assertRaises(ValueError, msg=line):
                parse_timeout(shlex.split(line))


if __name__ == "__main__":
    unittest.main()

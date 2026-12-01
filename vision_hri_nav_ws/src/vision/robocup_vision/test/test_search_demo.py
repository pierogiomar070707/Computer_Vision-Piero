import json
from types import SimpleNamespace
import unittest

from robocup_vision.search_demo import SearchDemo, parse_search_command


class SearchDemoTests(unittest.TestCase):
    def test_command_parser_and_invalid_timeout(self):
        self.assertEqual(parse_search_command("spoon"), ("search", "spoon", None))
        self.assertEqual(parse_search_command("buscar SPOON --timeout 60"), ("search", "spoon", 60.0))
        self.assertEqual(parse_search_command("spoon --timeout 0"), ("search", "spoon", 0.0))
        self.assertEqual(parse_search_command("cancelar"), ("cancelar", None, None))
        for command in ("", "buscar", "spoon --timeout", "spoon --timeout -1", "spoon --timeout nan",
                        "spoon --timeout inf", "spoon --timeout a", "cancelar --timeout 60",
                        "spoon --timeout 60 extra", '"unterminated'):
            with self.assertRaises(ValueError, msg=command):
                parse_search_command(command)

    def test_payload_cancel_and_wait_for_matching_terminal_reply(self):
        sent = []
        peer = SimpleNamespace(pending=None, available_classes={"spoon"},
            get_logger=lambda: SimpleNamespace(warning=lambda msg: None),
            requests=SimpleNamespace(get_subscription_count=lambda: 1,
                publish=lambda msg: sent.append(json.loads(msg.data))))
        SearchDemo.request_object(peer, "buscar spoon --timeout 60")
        self.assertEqual(sent[-1]["timeout_sec"], 60.0)
        rid = peer.pending
        SearchDemo.request_object(peer, "cancelar")
        self.assertEqual(sent[-1], dict(request_id=rid, action="cancel"))
        self.assertEqual(peer.pending, rid)
        SearchDemo.result(peer, SimpleNamespace(data=json.dumps(dict(request_id="other", class_name="spoon", status="cancelled"))))
        self.assertEqual(peer.pending, rid)
        SearchDemo.result(peer, SimpleNamespace(data=json.dumps(dict(request_id=rid, class_name="spoon", status="cancelled"))))
        self.assertIsNone(peer.pending)


if __name__ == "__main__":
    unittest.main()

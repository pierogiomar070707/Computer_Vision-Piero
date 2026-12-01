import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from robocup_vision.face_core import FaceStore, EnrollmentBuffer, embedding


def vector(index):
    value = np.zeros(128, dtype=np.float32)
    value[index] = 1
    return value


class FaceCoreTests(unittest.TestCase):
    def test_reject_invalid_features(self):
        for invalid in ([0]*128, [1]*127, [float("nan")]*128, [float("inf")]*128):
            with self.assertRaises(ValueError):
                embedding(invalid)

    def test_atomic_roundtrip_string_ids_and_replace_one_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = FaceStore(tmp)
            store.register("../invitado_1", "Piero", [vector(0)])
            self.assertEqual(len(list(Path(tmp).glob("*.json"))), 1)
            recovered = FaceStore(tmp)
            self.assertEqual(recovered.records["../invitado_1"]["person_name"], "Piero")
            self.assertTrue(recovered.match(vector(0), "../invitado_1", .45, .05)[0])
            self.assertFalse(recovered.match(vector(1), "../invitado_1", .45, .05)[0])
            self.assertTrue(recovered.register("../invitado_1", "Otro", [vector(1)]))
            replaced = FaceStore(tmp)
            self.assertEqual(len(list(Path(tmp).glob("*.json"))), 1)
            self.assertEqual(replaced.records["../invitado_1"]["person_name"], "Otro")
            self.assertTrue(replaced.match(vector(1), "../invitado_1", .45, .05)[0])
            self.assertFalse(replaced.match(vector(0), "../invitado_1", .45, .05)[0])

    def test_failed_replace_preserves_previous_record_and_optional_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = FaceStore(tmp)
            store.register("invitado_1", "Piero", [vector(0)])
            old_bytes = store.path("invitado_1").read_bytes()
            with patch("robocup_vision.face_core.os.replace", side_effect=OSError("disk failure")):
                with self.assertRaises(OSError):
                    store.register("invitado_1", "Otro", [vector(1)])
            self.assertEqual(store.path("invitado_1").read_bytes(), old_bytes)
            self.assertTrue(store.match(vector(0), "invitado_1", .45, .05)[0])
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)
            store.register("invitado_1", "", [vector(1)])
            self.assertEqual(FaceStore(tmp).records["invitado_1"]["person_name"], "Piero")

    def test_ambiguous_identity_does_not_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = FaceStore(tmp)
            store.register("one", "", [vector(0)])
            store.register("two", "", [vector(0)])
            self.assertFalse(store.match(vector(0), "one", .45, .05)[0])

    def test_sample_spacing_and_identity_consistency(self):
        buf = EnrollmentBuffer(3, .3, .45)
        self.assertFalse(buf.add(vector(0), 0))
        self.assertFalse(buf.add(vector(0), .1))
        self.assertEqual(len(buf.samples), 1)
        self.assertFalse(buf.add(vector(0), .31))
        with self.assertRaisesRegex(ValueError, "inconsistent"):
            buf.add(vector(1), .62)
        self.assertEqual(len(buf.samples), 0)
        for now in (1., 2.):
            self.assertFalse(buf.add(vector(0), now))
        self.assertTrue(buf.add(vector(0), 3.))

    def test_corrupt_record_fails_explicitly(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"broken.json").write_text(json.dumps({"wrong": "schema"}))
            with self.assertRaisesRegex(ValueError, "Registro facial inválido"):
                FaceStore(tmp)


if __name__ == "__main__":
    unittest.main()

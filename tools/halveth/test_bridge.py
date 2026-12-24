"""Offline checks for the mapping boundary. The ledger has its own test suite."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bridge
sys.path.pop(0)


def capture(case, payloads):
    return {"case": case, "payload_sha256_values": {key: value.hex() for key, value in payloads.items()}}


def event(name, source, digit):
    return dict(id=name, source=source, sha256=digit*64, size=983, observed_at="2026-12-24T11:15:12Z")


def packet(rows):
    return json.dumps(dict(schema="halveth.quantus.audit.v1", artifacts=rows,
                           started_at="2026-12-24T11:15:00Z", checked_at="2026-12-24T11:15:30Z",
                           ignored_detail="DO_NOT_FORWARD")).encode()


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.rows = [event(name, source, digit) for source, digit in
                     [("website", "a"), ("candidate", "b")]
                     for name in (bridge.EXE, "components.json")]
        self.rows[-1]["sha256"] = self.rows[1]["sha256"] = "c"*64

    def test_hash_values_are_not_executable_payloads_or_authorizations(self):
        result = bridge.convert(packet(self.rows), capture)
        self.assertNotIn("DO_NOT_FORWARD", json.dumps(result))
        records = result["case"]["records"]
        self.assertEqual(len({r["id"] for r in records}), 4)
        self.assertEqual(len(set(result["payload_sha256_values"].values())), 3)
        for record in records:
            self.assertEqual(record["origin"], "UNKNOWN")
            self.assertEqual(record["verdict"], "open")
            self.assertEqual(record["event"], "2026-12-24T11:15:12Z")
            self.assertEqual(record["available"], "2026-12-24T11:15:30Z")
        self.assertEqual(result["quantus"]["website_vs_candidate"], {
            bridge.EXE: "DIFFERENT_REPORTED_SHA256", "components.json": "SAME_REPORTED_SHA256"})

    def test_conflict_and_incomplete_capture(self):
        self.assertEqual(bridge.comparison(self.rows[:2], bridge.EXE), "UNKNOWN")
        self.rows.append(event(bridge.EXE, "website", "d"))
        self.assertEqual(bridge.comparison(self.rows, bridge.EXE), "AMBIGUOUS")

    def test_invalid_input_rejected(self):
        for change in (dict(observed_at="2026-12-25T00:00:00Z"), dict(size=True),
                       dict(sha256="0"*63), dict(id="../bad"), dict(size=1, sha256="c"*64)):
            with self.assertRaises(ValueError):
                bridge.convert(packet([*self.rows, {**self.rows[0], **change}]), capture)
        with self.assertRaises(ValueError):
            bridge.convert(b'{"a":1,"a":2}', capture)

    def test_write_once(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.json"
            audit.write_bytes(packet(self.rows))
            target = bridge.write_once(audit, capture)
            self.assertEqual(target, audit.with_name("occurrences.json"))
            first = target.read_bytes()
            with self.assertRaises(FileExistsError):
                bridge.write_once(audit, capture)
            self.assertEqual(first, target.read_bytes())
            self.assertEqual(audit.read_bytes(), packet(self.rows))


if __name__ == "__main__":
    unittest.main()

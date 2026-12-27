"""Public observations are synthetic. Test boundaries without using host data."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import etagen


class EtagenTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "example.json"
        self.data = json.loads((ROOT / "src/etagen-demo.json").read_text(encoding="utf-8"))

    def write(self, obj):
        self.src.write_text(json.dumps(obj), encoding="utf-8")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", "src/garden.py", "etagen", *args],
                              cwd=ROOT, capture_output=True, timeout=10)

    def test_six_lanes_equal_time_and_unplaced_question(self):
        demo = etagen.prepare()
        self.assertEqual(len(set(p["layer"] for p in demo["points"])), 6)
        self.assertEqual(demo["points"][1]["at"], demo["points"][2]["at"])
        self.assertNotEqual(demo["points"][1]["cluster"], demo["points"][2]["cluster"])
        self.assertIsNone(demo["points"][-1]["at"])
        self.assertEqual(demo["evidence"], "DECLARED_NOT_VERIFIED")
        self.assertEqual(etagen.render(demo), (ROOT / "docs/etagen.html").read_bytes())

    def test_wrong_inputs_fail_closed(self):
        for delta in [{"at": True}, {"at": 86400000}, {"state": "PROVEN"},
                      {"layer": -1}, {"layer": True}, {"id": "netz"}, {"trigger": ""},
                      {"source": "\u202e"}, {"end": 10}, {"unrelated": "text"},
                      {"frame": {"total": 70, "encrypted": 11}}]:
            with self.subTest(delta=delta):
                candidate = copy.deepcopy(self.data)
                candidate["points"][0].update(delta)
                self.write(candidate)
                with self.assertRaises(ValueError):
                    etagen.prepare(self.src)

    def test_frame_and_gap(self):
        for idx, field, value in [(4, "end", 1), (4, "at", None),
                                  (6, "frame", {"total": 572, "encrypted": 512}),
                                  (6, "frame", {"total": 59, "encrypted": 0})]:
            with self.subTest(field=field):
                candidate = copy.deepcopy(self.data)
                candidate["points"][idx][field] = value
                self.write(candidate)
                with self.assertRaises(ValueError):
                    etagen.prepare(self.src)

    def test_input_bounds(self):
        for data in [b'{"id":1,"id":2}', b'\xff', b' '*(128*1024+1), b'['*2000+b']'*2000]:
            self.src.write_bytes(data)
            with self.assertRaises(ValueError):
                etagen.prepare(self.src)

    def test_notes_are_text(self):
        malicious = "</script><script>window.injected=true</script>"
        self.data["question"] = malicious
        self.write(self.data)
        output = etagen.render(etagen.prepare(self.src)).decode("utf-8")
        self.assertNotIn(malicious, output)
        self.assertNotIn("innerHTML", output)
        self.assertIn("connect-src 'none'", output)
        self.assertIn("Lokale Notizen", output)
        self.assertNotIn("Synthetisches Beispiel", output)

    def test_bound_resume(self):
        self.write(self.data)
        digest = sha256(self.src.read_bytes()).hexdigest()
        args = ["--input", self.src, "--stand", digest, "--punkt", "ende", "--json"]
        result = self.cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["points"], [self.data["points"][2]])
        self.src.write_bytes(self.src.read_bytes()+b"\n")
        self.assertNotEqual(self.cli(*args).returncode, 0)
        self.assertNotEqual(self.cli("--punkt", "missing").returncode, 0)
        self.assertNotEqual(self.cli("--stand", "").returncode, 0)

    def test_export_exclusive_and_template(self):
        self.assertEqual(json.loads(self.cli("--vorlage").stdout), self.data)
        html = self.root / "fresh.html"
        self.assertEqual(self.cli("--html", html).returncode, 0)
        html.write_bytes(b"untouched")
        self.assertNotEqual(self.cli("--html", html).returncode, 0)
        self.assertEqual(html.read_bytes(), b"untouched")
        self.assertNotEqual(self.cli("--html", self.src).returncode, 0)

    def history(self):
        source = etagen.prepare()
        draft = dict(schema='halveth.pulsar.v1', base=source['digest'], point='ende', versions=[])
        prev = source['digest']
        for i, status in enumerate(['DRAFT','READY_FOR_REVIEW','DRAFT'], 1):
            row = [i, f'2025-01-01T10:00:0{i}.000Z', status, 'Lesart '+str(i),
                   'Zuordnung fehlt', 'Laufbeleg', 'Quelle ergänzt', prev]
            body = [draft['schema'],draft['base'],draft['point'],*row]
            prev = sha256(json.dumps(body, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
            draft['versions'].append(row + [prev])
        return draft

    def test_return_from_review_preserves_original(self):
        original = etagen.prepare()
        draft = self.history()
        self.write(draft)
        r = self.cli('--pulsar', self.src, '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        output = json.loads(r.stdout)
        self.assertEqual(output['proposal'], draft)
        self.assertEqual(output['points'], [original['points'][2]])
        self.assertEqual(output['proposal']['versions'][-1][2], 'DRAFT')
        self.assertEqual(original, etagen.prepare())
        self.assertNotEqual(self.cli('--pulsar', self.src, '--punkt', 'netz').returncode, 0)
        self.assertNotEqual(self.cli('--pulsar', self.src, '--html', self.root/'never.html').returncode, 0)
        self.assertFalse((self.root/'never.html').exists())

    def test_draft_rejects_mismatches(self):
        original = etagen.prepare()
        for field, value in [(0, True),(1, 'yesterday'),(2,'ACCEPTED'),(3,'Geändert'),
                             (4,''),(5,'\x1b'),(6,' '),(7,'0'*64),(8,'0'*64)]:
            with self.subTest(field=field):
                draft = self.history()
                draft['versions'][0][field] = value
                self.write(draft)
                with self.assertRaises(ValueError):
                    etagen.verify_draft(self.src, original)
        for key, value in [('versions',[]),('point','netz'),('base','f'*64),('accept',True)]:
            draft = self.history()
            draft[key] = value
            self.write(draft)
            with self.assertRaises(ValueError):
                etagen.verify_draft(self.src, original)

"""Read-only readiness checks using a synthetic HALVETH installation."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1] / "tools" / "halveth"
sys.path.insert(0, str(HERE))
import ready
sys.path.pop(0)
rt = ready.rt


class ReadyTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(rt, "STATE", self.home))
        self.enterContext(patch.object(rt, "HERE", self.home))
        self.enterContext(patch.object(rt, "album_repository", return_value={"status":"CURRENT", "head":"a"*40}))
        self.enterContext(patch.object(rt, "repository", return_value={"status":"CURRENT", "head":"a"*40}))
        self.enterContext(patch.object(ready, "tools", return_value=[]))
        self.opener = self.enterContext(patch.object(ready.urllib.request, "build_opener"))
        self.profile = self.enterContext(patch.object(rt, "profile", return_value={
            "status":"PINNED_HISTORICAL", "adapter_status":"PINNED_HISTORICAL",
            "review_requirements":{"checks":{"adapter":"PRESENT"}}}))
        for name in ["check_station.py", "station/audit.py", "fegefeuer/occurrences.py",
                     "bin/quantus/quantus.sh"] + ["work/" + p for p in rt.PUBLISH]:
            p = self.home / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("demo", encoding="utf-8")
        self.script = self.home / "bin/quantus/quantus.sh"
        self.source = '    case "$1" in\n' + ''.join(
            f'        {k})\n            _halveth_router_run bash "{self.script.as_posix()}" ;;\n'
            for k in ("ai", "quantus", "studio", "status", "pruefen"))
        self.base = self.home / "bindings-v1.json"
        rt.write(self.base, rt.expected(rt.bindings(self.source)))

    def check(self, code, remote=False):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ready.run(self.source, remote), code, out.getvalue())
        self.assertIn("HISTORISCH", out.getvalue())
        self.assertNotIn(str(self.home), out.getvalue())
        if not remote:
            self.opener.assert_not_called()
        return out.getvalue()

    def test_offline(self):
        self.assertIn("halveth quantus audit --web", self.check(0))

    def test_explicit_path_has_no_home_dependency(self):
        with patch.object(Path, 'home', side_effect=RuntimeError('No user directory')):
            self.assertEqual(rt.expand(self.script.as_posix()), self.script)
            self.check(0)

    def test_route_changed_beats_unavailable(self):
        self.script.write_text("changed")
        (self.home / "station/audit.py").unlink()
        self.assertIn("ABWEICHUNG", self.check(1))

    def test_new_release_uses_current_reference(self):
        (self.home / "station/audit.py").write_text("next")
        self.check(1)
        rt.write(self.home / "release.json", {"files":rt.extension()})
        self.check(0)

    def test_unknown_reference(self):
        base = json.loads(self.base.read_bytes())
        del base["extension"]
        self.base.write_text(json.dumps(base))
        self.check(2)

    def test_missing_publisher(self):
        (self.home / "work" / rt.PUBLISH[0]).unlink()
        self.assertIn("4/5", self.check(2))

    def test_no_binding_does_not_execute_stdin(self):
        self.source = '$(touch invalid)\nPRIVATE'
        self.assertNotIn("PRIVATE", self.check(2))

    def test_review(self):
        self.profile.return_value = {"status":"UNKNOWN"}
        self.assertIn("halveth ai review-status", self.check(2))
        self.profile.return_value = {"status":"DIVERGED"}
        self.check(1)

    def test_live_matches_differs_and_malformed(self):
        response = self.opener.return_value.open.return_value.__enter__.return_value
        response.status = 200
        response.geturl.return_value = ready.URL
        for sha, code in (("a"*40, 0), ("b"*40, 2), ("nonsense", 2)):
            response.read.return_value = json.dumps({"ref":"refs/heads/main", "object":{"type":"commit", "sha":sha}})
            self.check(code, True)
        args, kwargs = self.opener.return_value.open.call_args
        self.assertEqual(args[0].full_url, ready.URL)
        self.assertFalse(args[0].has_header("Authorization"))
        self.assertEqual(kwargs["timeout"], 8)
        response.geturl.return_value = "https://invalid.invalid"
        self.check(2, True)

    def test_outage_no_exception_text(self):
        self.opener.return_value.open.side_effect = TimeoutError("PRIVATE")
        self.assertNotIn("PRIVATE", self.check(2, True))

    def test_receipt_uuid_is_not_a_timestamp(self):
        older = self.home / "20200101T010000Z-album-ffffffff"
        newer = self.home / "20200101T010000Z-album-00000000"
        for root, when in ((older, 1600000000), (newer, 1600000002)):
            rt.write(root / "manifest.json", {"schema":"halveth.album.delta.v1", "status":"VERIFIED"})
            marker = root / "manifest.sha256"
            marker.write_text("bad" if root == older else rt.sha((root / "manifest.json").read_bytes()))
            os.utime(marker, (when, when))
        self.assertEqual(rt.latest_album(), newer)
        self.assertIn("VERIFIED", ready.history("album"))
        os.utime(older / "manifest.sha256", (1600000002, 1600000002))
        self.assertIsNone(rt.latest_album())
        self.assertEqual(ready.history("album"), "offen")
        (older / "manifest.sha256").unlink()
        self.assertIsNone(rt.latest_album())

    def test_history_does_not_approve_or_block(self):
        d = self.home / "20200101T010000Z-album-abcdef01"
        rt.write(d / "manifest.json", {"schema":"halveth.album.delta.v1", "status":"VERIFIED"})
        h = d / "manifest.sha256"
        h.write_text(rt.sha((d / "manifest.json").read_bytes()))
        q = self.home / "20200101T010000Z-quantus-demo"
        rt.write(q / "audit.json", {"schema":"halveth.quantus.audit.v1", "status":"FAIL", "mode":"web",
                                   "checked_at":"2020-01-01T01:00:00+00:00"})
        self.assertRegex(self.check(0), r"HISTORISCH .*VERIFIED vor \d+ min .*web FAIL vor \d+ min")
        h.write_text("bad")
        self.assertIn("Manifest abweichend", self.check(0))
        self.base.unlink()
        self.check(2)


class DependencyTests(unittest.TestCase):
    def test_missing_node(self):
        with patch.object(ready.shutil, "which", return_value=None), \
             patch.object(subprocess, "run", side_effect=FileNotFoundError()):
            self.assertIn("Node.js mit WebSocket", ready.tools())
            self.assertIn("ssh", ready.tools())

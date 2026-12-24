"""Synthetic archives in disposable Git fixtures, no network."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

TOOL = Path(__file__).with_name("history_check.py").resolve()
BASE = "research/lifecycle-echo/"


class HistoryTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.root), "-c", "user.name=Test", "-c", "user.email=t@example.org",
             "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args]).decode().strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.archive = self.root / "fixture.zip"
        self.git("init", "-q", "-b", "main")
        folder = self.root / BASE
        folder.mkdir(parents=True)
        (folder / "lifecycle_probe.py").write_bytes(b"def instance(): pass\n")
        self.git("add", "research")
        self.git("commit", "-qm", "base")
        self.git("switch", "-qc", "experiment")
        self.data = {
            "renewal_probe.py": b"raise SystemExit(51)\nclass Authority: pass\n",
            "durable_receiver_probe.py": b"import sqlite3\ndef restart(): pass\n",
            "renewal-contract.md": b"# Primary\n## Secondary\n",
            "durable-receiver.md": b"# Recovery\n",
        }
        for name, raw in self.data.items():
            (folder / name).write_bytes(raw)
        self.git("add", "research")
        self.git("commit", "-qm", "experiment")
        self.tip = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "main")

    def run_tool(self, status, duplicate=False):
        with zipfile.ZipFile(self.archive, "w") as archive:
            for name, raw in self.data.items():
                archive.writestr(BASE + name, raw)
            if duplicate:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    archive.writestr(BASE + name, raw)
        result = subprocess.run([sys.executable, "-IB", str(TOOL), "--repo", str(self.root),
                                 "--archive", str(self.archive), "--tip", self.tip],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn(str(self.root), result.stdout)
        self.assertNotIn(self.tip, result.stdout)
        self.assertEqual(self.git("branch", "--show-current"), "main")
        return json.loads(result.stdout)

    def test_static_only(self):
        out = self.run_tool(0)
        self.assertEqual(out["semantic_equivalence"], "UNKNOWN")
        self.assertEqual(out["main_probe"]["functions"], ["instance"])
        records = out["files"]
        self.assertEqual(records["renewal_probe.py"]["summary"]["classes"], ["Authority"])
        self.assertEqual(records["renewal-contract.md"]["summary"]["atx_heading_lines"], 2)
        self.assertIn("sqlite", records["durable_receiver_probe.py"]["mentions_not_in_main_probe"])

    def test_byte_change(self):
        self.data["renewal_probe.py"] += b"\n"
        self.assertEqual(self.run_tool(1)["status"], "MISMATCH")

    def test_incomplete(self):
        self.run_tool(2, duplicate=True)
        self.data.pop("renewal-contract.md")
        self.assertEqual(self.run_tool(2)["status"], "INCOMPLETE")


if __name__ == "__main__":
    unittest.main()

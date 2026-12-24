"""Disk-only comparison. All inputs are synthetic, no executable is launched."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "halveth"))
import miner_file as mf
sys.path.pop(0)


class MinerFileTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.station = self.home / "station"
        self.station.mkdir()
        self.root = self.home / "50_RUNTIME" / "QUANTUS_MAINNET"
        self.path = self.root / "Workers" / "v4" / "quantus-miner-windows-v4.2.1.exe"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"fixture")
        self.enterContext(patch.dict(os.environ, HALVETH_PROJECTS=str(self.home / "Projects"),
                                    HALVETH_STATION_PATH=str(self.station)))
        self.enterContext(patch.object(mf, "PIN", hashlib.sha256(b"fixture").hexdigest()))
        self.seal(mf.PIN)

    def seal(self, pin):
        code = f'raise RuntimeError("never execute")\nWINDOWS_MINER = "{pin}"\r\n'.encode()
        (self.station / "chain.py").write_bytes(code)
        files = {"station/chain.py":hashlib.sha256(code).hexdigest()}
        (self.station / "release.json").write_text(json.dumps({"files":files}))

    def result(self, expected, *args):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(mf.main([str(a) for a in args]), expected, out.getvalue())
        text = out.getvalue()
        self.assertIn("Prozess ungeprüft", text)
        self.assertNotIn(str(self.home), text)
        return text

    def test_match_and_both_names(self):
        self.assertIn(mf.PIN, self.result(0))
        file = self.root / "QUANTUS-MINER-WINDOWS-X86_64.EXE"
        file.write_bytes(b"fixture")
        self.assertEqual(self.result(0).count("SHA-256"), 2)
        file.write_bytes(b"local build")
        self.assertIn("ABWEICHUNG", self.result(1))

    def test_explicit_and_unconfigured(self):
        del os.environ["HALVETH_PROJECTS"]
        self.result(2)
        self.result(0, self.path)
        self.result(2, self.path.name)
        self.result(2, self.path.parent / ".." / "v4" / self.path.name)
        self.result(2, self.station / "chain.py")

    def test_seal_and_version_required(self):
        (self.station / "chain.py").write_bytes(b"changed")
        self.assertIn(mf.PIN, self.result(2))
        self.seal("a"*64)
        self.assertIn("Stationsreferenz", self.result(2))
        (self.station / "release.json").unlink()
        self.result(2)

    def test_no_database_or_outside_search(self):
        for parent in (self.root / "chains", self.root / "DB", self.home / "elsewhere",
                       self.root / "a/b/c/d/e"):
            parent.mkdir(parents=True)
            (parent / self.path.name).write_bytes(b"other")
        self.assertEqual(self.result(0).count("SHA-256"), 1)
        self.path.unlink()
        self.result(2)

    def test_search_budget(self):
        with patch.object(mf, "LIMIT", 0):
            self.result(2)
            self.result(0, self.path)

    def test_reject_symlink_and_linked_ancestor(self):
        linked = self.home / self.path.name
        folder = self.home / "redirect"
        try:
            linked.symlink_to(self.path)
            folder.symlink_to(self.path.parent, target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.result(2, linked)
        self.result(2, folder / self.path.name)

    def test_oversize_file_or_changed_handle(self):
        with patch.object(os.path, "samestat", return_value=False):
            with self.assertRaises(ValueError):
                mf.read(self.path)
        with self.path.open("wb") as stream:
            stream.truncate(513 << 10)
        with self.assertRaises(ValueError):
            mf.read(self.path, metadata=True)

    def test_unreadable_directory_and_bad_filename(self):
        self.path.unlink()
        self.path.mkdir()
        self.result(2)
        with patch.object(os, "scandir", side_effect=PermissionError("private")):
            self.assertNotIn("private", self.result(2))

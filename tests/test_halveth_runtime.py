"""Run HALVETH routing checks in isolation from the console and browser suites."""
from pathlib import Path
import subprocess
import sys
import unittest


class RuntimeContracts(unittest.TestCase):
    def test_halveth_subsuite(self):
        home = Path(__file__).resolve().parents[1] / "tools" / "halveth"
        self.assertTrue((home / "test_shell.py").is_file())
        p = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-m", "unittest", "discover",
             "-s", str(home), "-p", "test_*.py", "-v"],
            cwd=home, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", timeout=250,
        )
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertRegex(p.stdout, r"Ran [1-9]\d* tests", p.stdout)
        print(p.stdout.strip().split("----------------------------------------------------------------------")[-1].strip())

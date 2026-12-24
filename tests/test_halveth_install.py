"""Static and synthetic tests of the opt-in Bash setup. No network or personal shell."""
import ast
import hashlib
from pathlib import Path
import subprocess
import shutil
import unittest


BASE = Path(__file__).resolve().parents[1]/"tools"/"halveth"
ENTRY = BASE/"einrichten.bash"


class SetupContract(unittest.TestCase):
    def test_literal_release_sources(self):
        text = ENTRY.read_text("utf-8")
        py = text.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        tree = ast.parse(py)
        pins = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id=="pins")
        self.assertIn("runtime.bash", pins)
        self.assertIn("fegefeuer/occurrences.py", pins)
        for file, value in pins.items():
            self.assertRegex(value, r"^[a-f0-9]{64}$")
            if "/" not in file:
                self.assertEqual(value, hashlib.sha256((BASE/file).read_bytes()).hexdigest(), file)

    @unittest.skipUnless(shutil.which("bash") and __import__("os").name != "nt", "POSIX Bash")
    def test_parses_and_requires_sourcing(self):
        subprocess.run(["bash","-n",str(ENTRY)],check=True)
        p=subprocess.run(["bash",str(ENTRY)],capture_output=True,timeout=10)
        self.assertEqual(p.returncode,2)
        self.assertIn(b"source",p.stderr)

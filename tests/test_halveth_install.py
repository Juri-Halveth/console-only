"""Static and synthetic tests of the opt-in Bash setup. No network or personal shell."""
import ast
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch


BASE = Path(__file__).resolve().parents[1]/"tools"/"halveth"
ENTRY = BASE/"einrichten.bash"


class SetupContract(unittest.TestCase):
    def helpers(self, home):
        py = ENTRY.read_text("utf-8").split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]
        tree = ast.parse(py)
        tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                     and n.name in ("git_source", "require", "settings")]
        context = dict(os=os, shlex=shlex, subprocess=subprocess, shutil=shutil,
                       tempfile=tempfile, home=home)
        exec(compile(tree, str(ENTRY), "exec"), context)
        return context

    def test_persistent_state_selection(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"local user's state"
            with patch.dict(os.environ, {"HALVETH_LOCAL_STATE":str(target)}, clear=True):
                result = self.helpers(Path(d))["settings"]().decode()
            self.assertIn("export HALVETH_LOCAL_STATE="+shlex.quote(str(target)),result)

    def test_fallback_reads_exact_revision(self):
        commit = "b"*40
        def fake(cmd, **kwargs):
            if "fetch" in cmd:
                raise subprocess.CalledProcessError(1,cmd)
            if cmd[0]=="git":
                return subprocess.CompletedProcess(cmd,0,b"")
            if "/commits/" in cmd[2]:
                self.assertTrue(cmd[2].endswith("/"+commit))
                return subprocess.CompletedProcess(cmd,0,commit.encode())
            self.assertEqual(cmd[2],"repos/owner/repo/contents/source?ref="+commit)
            return subprocess.CompletedProcess(cmd,0,b"checked source")
        with patch.object(subprocess,"run",side_effect=fake), patch.object(shutil,"which",return_value="gh"):
            result=self.helpers(None)["git_source"]("owner/repo",commit,{"source":"target"})
        self.assertEqual(result,{"target":b"checked source"})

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

"""Original NOVA output format, with synthetic fixtures only."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
SPEC = spec_from_file_location("review_readback", TOOLS/"halveth"/"review_readback.py")
reader = module_from_spec(SPEC)
SPEC.loader.exec_module(reader)
PIN = "a" * 64
SOURCE = "src_" + "b" * 20
ROUTER = f'''halveth ()
{{
    case "$1" in
        ai)
            export HALVETH_NOVA_CATALOG='E:/research';
            export HALVETH_NOVA_CATALOG='C:/private review' HALVETH_REVIEW_SHA256='{PIN}';
        ;;
    esac
}}
'''.encode()


def reply(**changes):
    result = dict(status="NOVA_READBACK", source_id=SOURCE, sha256=PIN)
    result.update(changes)
    return ("NOVA WORKSPACE: C:\\private review\\knowledge\r\nRESULT: " +
            json.dumps(result, ensure_ascii=False) + "\r\n").encode()


def packet(response=None, original=ROUTER):
    return original + b"\0" + (reply() if response is None else response)


class ReadbackTests(unittest.TestCase):
    def test_adapter_format_without_executing_adapter(self):
        adapter = (TOOLS/"qwen"/"HALVETH-Qwen-NOVA-v3.sh").read_text(encoding="utf-8")
        self.assertIn("print('NOVA WORKSPACE:',WORK,flush=True)", adapter)
        self.assertIn("dict(status='NOVA_READBACK',source_id=r['source_id'],sha256=r['sha256'])", adapter)
        self.assertIn("print('RESULT:',json.dumps(result,ensure_ascii=False))", adapter)
        with patch.object(subprocess, "Popen", side_effect=AssertionError("no subprocess")):
            for ending in (b"\r\n", b"\r", b"\n", b""):
                self.assertEqual(reader.check(packet(reply().rstrip() + ending)), 0)

    def test_pin_and_status_disagreement(self):
        self.assertEqual(reader.check(packet(reply(sha256="c"*64))), 1)
        self.assertEqual(reader.check(packet(reply(status="NOVA_OTHER"))), 1)
        self.assertEqual(reader.check(packet(original=ROUTER.replace(PIN.encode(), b""))), 2)
        other = ROUTER.replace(b";\n        ;;", b" HALVETH_REVIEW_SHA256=" + b"c"*64 + b";\n        ;;")
        self.assertEqual(reader.check(packet(original=other)), 2)

    def test_invalid_framing_and_ambiguous_json(self):
        duplicate = reply().replace(b'{"status":', b'{"status":"UNCONFIRMED","status":')
        cards = b'NOVA WORKSPACE: directory\nRESULT: {"status":"NOVA_READBACK","cards":[]}'
        for data in (b"", ROUTER+reply(), packet(b""), packet(b"\xff"), packet(b"\0"+reply()),
                     packet(reply()*2), packet(cards), packet(duplicate), packet(reply(extra=True)),
                     packet(reply(source_id="other")), packet(reply(sha256=123)),
                     packet(b"x"*(reader.MAX_REPLY+1)), packet(original=b"x"*(reader.MAX_ROUTER+1))):
            self.assertEqual(reader.check(data), 2)

    def test_isolated_cli_never_prints_original_data_or_creates_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            for data, status in ((packet(), 0), (packet(reply(sha256="f"*64)), 1), (packet(b""), 2)):
                proc = subprocess.run([sys.executable, "-I", "-B", reader.__file__],
                                      input=data, capture_output=True, timeout=10,
                                      env=dict(os.environ, HALVETH_LOCAL_STATE=tmp), cwd=tmp)
                self.assertEqual(proc.returncode, status, proc.stderr)
                self.assertEqual(len(proc.stdout.splitlines()), 1)
                self.assertFalse(proc.stderr)
                for text in (SOURCE, PIN, "private review", "HALVETH_REVIEW"):
                    self.assertNotIn(text.encode(), proc.stdout)
            self.assertEqual(list(Path(tmp).iterdir()), [])


if __name__ == "__main__":
    unittest.main()

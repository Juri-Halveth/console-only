"""Offline integration of runtime.bash with a synthetic, in-memory HALVETH."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


BASH = shutil.which("bash")
if os.name == "nt":
    # Avoid the WSL forwarding executable on Windows.
    git = shutil.which("git")
    roots = [Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git"]
    if git:
        roots.insert(0, Path(git).resolve().parents[1])
    BASH = next((str(p) for base in roots for p in (base/"bin/bash.exe", base/"usr/bin/bash.exe")
                 if p.is_file()), None)
RUNTIME = Path(__file__).resolve().with_name("runtime.bash")
# Bash must render this declaration itself. Whitespace differs between versions.
# Never load a personal startup file, real dispatcher or external module.
ORIGINAL = r'''
halveth() {
    printf '%s\0' "$@" >> calls
    case "$1" in
        status|pruefen)
            [[ "$(declare -f halveth)" == "$before" ]] || return 97
            return "$original_rc" ;;
        ai)
            local module="$HOME/adapter"
            local HALVETH_ADAPTER_SHA256=0000000000000000000000000000000000000000000000000000000000000000
            return "$original_rc" ;;
        studio)
            return "$original_rc" ;;
        quantus)
            original_argument="$2" ;;
        vier-filme)
            return 91 ;;
        -h|help|--help)
            printf '%s\n' 'original help' ;;
    esac
}
original_rc=0
before=$(declare -f halveth)
source "$1"
'''


@unittest.skipUnless(BASH, "Bash unavailable")
class ShellTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="shell test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.state = self.root / "private receipts"
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("BASH_FUNC_", "HALVETH_", "GIT_"))
                    and k not in ("BASH_ENV", "ENV", "BASHOPTS", "SHELLOPTS", "CDPATH")}
        self.env.update(HOME=self.root.as_posix(), USERPROFILE=str(self.root),
                        HALVETH_LOCAL_STATE=str(self.state))

    def shell(self, script, expected=0, prefix=ORIGINAL):
        result = subprocess.run(
            [BASH, "--noprofile", "--norc", "-c",
             "set -euo pipefail\n" + prefix + "\n" + script,
             "test-shell", RUNTIME.as_posix()],
            cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
            capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result

    def calls(self):
        trace = self.root / "calls"
        if not trace.exists():
            return []
        return trace.read_bytes().decode("utf-8").split("\0")[:-1]

    def test_self_check_sees_original_and_incomplete_is_reported(self):
        result = self.shell('''
            _halveth_audit_check init
            halveth status
            halveth pruefen
        ''', expected=2)
        self.assertEqual(self.calls(), ["status", "pruefen"])
        self.assertIn("UNKNOWN", result.stdout)
        audits = list(self.state.glob("*/audit.json"))
        self.assertEqual(len(audits), 2)
        for report in audits:
            routes = json.loads(report.read_bytes())["routes"]
            self.assertEqual(routes["status"]["status"], "PINNED_HISTORICAL")
            self.assertEqual(routes["quantus"]["status"], "UNKNOWN")

    def test_explicit_binding_checks_never_dispatch_actions(self):
        self.shell('''
            _halveth_audit_check init
            halveth status --bindings
            halveth pruefen --bindings
        ''', expected=2)
        self.assertEqual(self.calls(), [])
        self.assertEqual(len(list(self.state.glob("*/audit.json"))), 2)

    def test_original_failure_survives_incomplete_inventory(self):
        self.shell('''
            _halveth_audit_check init
            original_rc=17
            halveth pruefen
        ''', expected=17)
        self.assertEqual(self.calls(), ["pruefen"])

    def test_unknown_profile_preserves_argv_and_original_result(self):
        result = self.shell(r'''
            original_rc=19
            halveth ai --custom 'space here' '' '*' '$(echo literal)'
        ''', expected=19)
        self.assertIn('"status": "UNKNOWN"', result.stderr)
        self.assertEqual(self.calls(), ["ai", "--custom", "space here", "", "*", "$(echo literal)"])

    def test_known_mismatch_stops_ai_but_allows_read_only_review(self):
        result = self.shell('''
            printf 'fixture' > adapter
            rc=0
            halveth ai qwen || rc=$?
            [[ $rc == 1 ]] || exit 98
            halveth ai review-status
        ''')
        self.assertIn("DIVERGED", result.stderr)
        self.assertEqual(self.calls(), ["ai", "review-status"])

    def test_passthrough_keeps_arguments_and_shell_side_effects(self):
        self.shell('''
            halveth status --filter 'two words'
            halveth quantus 'local only' --check
            [[ $original_argument == 'local only' ]]
        ''')
        self.assertEqual(self.calls(), ["status", "--filter", "two words",
                                        "quantus", "local only", "--check"])
        self.assertFalse(self.state.exists())

    def test_repeated_source_and_exact_restoration(self):
        result = self.shell('''
            installed=$(declare -f halveth)
            [[ "$installed" != "$before" ]]
            source "$1"
            [[ "$(declare -f halveth)" == "$installed" ]]
            halveth help
            halveth status --ohne-erweiterung
            [[ "$(declare -f halveth)" == "$before" ]]
            halveth status
        ''')
        self.assertEqual(result.stdout.count("original help"), 1)
        self.assertEqual(result.stdout.count("status --bindings"), 1)
        self.assertEqual(self.calls(), ["help", "status"])
        self.assertFalse(self.state.exists())

    def test_missing_projects_never_trigger_sync(self):
        self.shell("halveth vier-filme sichern", expected=2)
        self.assertEqual(self.calls(), [])
        self.assertFalse(self.state.exists())

    def test_only_exact_lab_command_requests_fast_forward(self):
        self.shell("""
            _halveth_audit_python() {
                [[ $# == 2 && $1 == "$_halveth_audit_dir/lab_update.py" && $2 == --latest ]] || return 97
                flag=yes
            }
            rc=0
            halveth labor aktualisieren forciert || rc=$?
            [[ $rc == 2 && -z ${flag-} ]]
            halveth labor info
            [[ -z ${flag-} ]]
            halveth labor aktualisieren
            [[ $flag == yes ]]
        """)
        self.assertEqual(self.calls(), ["labor", "info"])

    def test_missing_dispatcher_rejected(self):
        self.shell('source "$1"', expected=2, prefix="")
        self.assertFalse(self.state.exists())

    def test_missing_python_does_not_skip_original_self_check(self):
        result = self.shell('''
            PATH=''
            halveth status
        ''', expected=2)
        self.assertIn("Python", result.stderr)
        self.assertEqual(self.calls(), ["status"])


if __name__ == "__main__":
    unittest.main()

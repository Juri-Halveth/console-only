#!/usr/bin/env python3
"""Run the existing adapter's offline test contract with explicit evidence scope."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


PUBLIC_SKIPS = {
    "__main__.Q7Tests.test_archived_scores_and_mutations",
    "__main__.Q7Tests.test_exact_bytes",
    "__main__.Q7Tests.test_legacy_and_prompt",
    "__main__.Q7Tests.test_sync_and_retraction",
    "__main__.ConditionTests.test_readonly_and_retraction",
}
RESULT_FIELDS = {"schema", "adapter_version", "tests_run", "failures", "errors", "skipped", "complete", "success", "required_complete"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Doppelter JSON-Schluessel: " + key)
            result[key] = value
        return result

    def constant(value):
        raise ValueError("Nicht endliche JSON-Zahl: " + value)

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_tests(adapter):
    source = adapter.read_text(encoding="utf-8")
    marker = "<<'HALVETH_NOVA_PY'\n"
    require(source.count(marker) == 1, "Python-Quellblock nicht eindeutig")
    body = source.split(marker, 1)[1].rsplit("\nHALVETH_NOVA_PY", 1)[0]
    tree = ast.parse(body, filename=str(adapter))
    names = set()
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        if not any(isinstance(base, ast.Attribute) and base.attr == "TestCase"
                   and isinstance(base.value, ast.Name) and base.value.id == "unittest"
                   for base in node.bases):
            continue
        for fn in node.body:
            if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"):
                names.add("__main__." + node.name + "." + fn.name)
    require(names, "Keine statisch erkennbaren Selbsttests")
    return names


def validate_result(result, names, mode):
    require(type(result) is dict and set(result) == RESULT_FIELDS,
            "Unerwartetes TEST_RESULT-Schema")
    require(result["schema"] == "halveth.nova.self-test.v1", "Unbekannter Selbsttestvertrag")
    require(type(result["adapter_version"]) is str and result["adapter_version"], "Adapterversion fehlt")
    require(result["required_complete"] is (mode == "full"), "Volltestanforderung passt nicht zum Modus")
    for key in ("tests_run", "failures", "errors"):
        require(type(result[key]) is int and result[key] >= 0, "Ungueltige Testzahl: " + key)
    require(result["tests_run"] == len(names), "Ausgefuehrte Testanzahl weicht vom Quellstand ab")
    require(type(result["complete"]) is bool and type(result["success"]) is bool,
            "Ungueltiger Teststatus")
    require(type(result["skipped"]) is list, "Ungueltige Skip-Liste")
    skipped = set()
    for row in result["skipped"]:
        require(type(row) is dict and set(row) == {"test", "reason"}, "Ungueltiger Skip-Eintrag")
        name, reason = row["test"], row["reason"]
        require(type(name) is str and name in names and name not in skipped,
                "Unbekannter oder doppelter ausgelassener Test")
        require(type(reason) is str and reason, "Auslassungsgrund fehlt")
        skipped.add(name)
    require(result["success"] is True and result["failures"] == 0 and result["errors"] == 0,
            "Selbsttest meldet Fehler")
    require(result["complete"] is (not skipped), "Vollstaendigkeitsstatus passt nicht zur Skip-Liste")
    if mode == "full":
        require(not skipped, "Lokaler Volltest darf keinen Test auslassen")
    else:
        require(skipped == PUBLIC_SKIPS, "Oeffentlicher Test darf nur die benannten Archivpruefungen auslassen")
    return sorted(skipped)


def run(args):
    root = Path(__file__).resolve().parent
    adapter = Path(args.adapter).resolve() if args.adapter else root / "HALVETH-Qwen-NOVA-v3.sh"
    lock_path = Path(args.lock).resolve() if args.lock else root / "sources.lock.json"
    lock = strict_json(lock_path.read_text(encoding="utf-8"))
    require(lock.get("schema") == "halveth.qwen.sources.v1", "Unbekannte Quellenbindung")
    core = Path(args.sync_core).resolve()
    require(digest(adapter) == lock["adapter"]["sha256"], "Adapterbytes weichen von Quellenbindung ab")
    require(digest(core) == lock["sync"]["sha256"], "SYNC-Core stimmt nicht mit Originalbindung ueberein")
    names = expected_tests(adapter)
    bash = args.bash or os.environ.get("HALVETH_GARDEN_BASH_EXE")
    if not bash and os.name != "nt":
        bash = shutil.which("bash")
    require(bool(bash) and Path(bash).is_absolute() and Path(bash).is_file(),
            "Absoluten vorhandenen Bash-Pfad mit --bash angeben (Windows: cygpath -am)")
    command = [str(bash), "--noprofile", "--norc", str(adapter), "self-test", "--sync-core", str(core)]
    bundle = None
    if args.mode == "full":
        require(bool(args.q7_bundle), "Volltest braucht --q7-bundle mit vorhandenem Originalarchiv")
        bundle = Path(args.q7_bundle).resolve()
        require(digest(bundle) == lock["q7_archive"]["sha256"], "Q7-Archiv stimmt nicht mit Originalbindung ueberein")
        command.extend(["--q7-bundle", str(bundle), "--require-complete-tests"])
    else:
        require(args.q7_bundle is None, "Public-Modus verwendet kein privates Q7-Archiv")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run(command, env=env, capture_output=True, timeout=180, check=False)
    stdout = result.stdout.decode("utf-8", "strict")
    stderr = result.stderr.decode("utf-8", "strict")
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
    require(result.returncode == 0, "Selbsttest-Prozess fehlgeschlagen: " + str(result.returncode))
    rows = [line[len("TEST_RESULT: "):] for line in stdout.splitlines() if line.startswith("TEST_RESULT: ")]
    require(len(rows) == 1, "Genau ein strukturierter Selbsttestbeleg erforderlich")
    test_result = strict_json(rows[0])
    skipped = validate_result(test_result, names, args.mode)
    require(digest(adapter) == lock["adapter"]["sha256"] and digest(core) == lock["sync"]["sha256"],
            "Quellbytes haben sich waehrend der Pruefung veraendert")
    if bundle is not None:
        require(digest(bundle) == lock["q7_archive"]["sha256"], "Archivbytes haben sich waehrend der Pruefung veraendert")
    receipt = {
        "schema": "halveth.qwen.contract-check.v1",
        "scope": "PUBLIC_OFFLINE_CONTRACT_WITH_DECLARED_PRIVATE_GAPS" if args.mode == "public" else "FULL_LOCAL_OFFLINE_CONTRACT",
        "mode": args.mode,
        "passed": True,
        "complete": not skipped,
        "adapter_sha256": digest(adapter),
        "sync_core_sha256": digest(core),
        "q7_archive_sha256": digest(bundle) if bundle else None,
        "tests_run": test_result["tests_run"],
        "passed_tests": test_result["tests_run"] - len(skipped),
        "skipped_tests": test_result["skipped"],
        "stdout_sha256": hashlib.sha256(result.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(result.stderr).hexdigest(),
        "model_calls": 0,
        "real_nova_access": False,
        "limits": "Offline self-tests use mock model/NOVA; this is not a live model or original Windows worktree measurement.",
    }
    encoded = json.dumps(receipt, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)
    print("CONTRACT_RESULT: " + json.dumps(receipt, ensure_ascii=False, allow_nan=False))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("public", "full"), required=True)
    parser.add_argument("--sync-core", required=True)
    parser.add_argument("--q7-bundle")
    parser.add_argument("--adapter")
    parser.add_argument("--lock")
    parser.add_argument("--bash")
    parser.add_argument("--output", help="New receipt file; an existing file is never overwritten")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print("CONTRACT STOP: " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

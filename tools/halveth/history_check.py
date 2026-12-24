"""Offline byte comparison of four historical Nachhall files with local Git.

Static summaries count names and tokens only. Nothing from the archive is
extracted, imported or executed. No automatic decision about a merge.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

BASE = "research/lifecycle-echo/"
FILES = ("durable_receiver_probe.py", "renewal_probe.py",
         "durable-receiver.md", "renewal-contract.md")
MAIN = "lifecycle_probe.py"
LIMIT = 2 * 1024 * 1024
TERMS = {
    "sqlite": r"sqlite",
    "checkpoint": r"checkpoint",
    "restart": r"restart|relaunch|wiederanlauf|neustart",
    "recovery": r"recover|restore|wiederherstell",
    "revocation": r"revok|revoc|widerruf",
    "instance": r"instance|instanz",
    "authority": r"authorit|befugnis",
    "child_process": r"subprocess|popen|multiprocessing",
}


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(
        ["git", "--no-pager", "-c", "core.fsmonitor=false", "-C", os.fspath(repo), *args],
        env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True,
    ).stdout


def blob(repo, commit, name):
    ref = commit + ":" + BASE + name
    size = int(git(repo, "cat-file", "-s", ref))
    if not 0 < size <= LIMIT or git(repo, "cat-file", "-t", ref).strip() != b"blob":
        raise ValueError("Invalid Git object")
    return git(repo, "show", "--no-textconv", "--no-ext-diff", ref)


def describe(name, raw):
    text = raw.decode("utf-8-sig")
    result = {"sha256": hashlib.sha256(raw).hexdigest(),
              "mentioned": sorted(k for k, regex in TERMS.items() if re.search(regex, text, re.I))}
    if name.endswith(".md"):
        result["atx_heading_lines"] = len(re.findall(r"^ {0,3}#{1,6}[ \t]+\S", text, re.M))
    else:
        nodes = list(ast.walk(ast.parse(text)))
        result["classes"] = sorted(n.name for n in nodes if isinstance(n, ast.ClassDef))
        result["functions"] = sorted(n.name for n in nodes
                                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)))
    return result


def compare(archive, repo, tip="HEAD"):
    if not re.fullmatch(r"HEAD|[0-9a-fA-F]{40}", tip):
        raise ValueError("Expected full local commit id")
    old, main = [git(repo, "rev-parse", "--verify", ref+"^{commit}").decode().strip()
                 for ref in (tip, "refs/heads/main")]
    baseline = describe(MAIN, blob(repo, main, MAIN))
    result = dict(schema="halveth.history.v1", status="MATCH", main_probe=baseline, files={},
                  semantic_equivalence="UNKNOWN", archive_code_executed=False,
                  scope="Four named files only. Mentions include comments and literals.")
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        for name in FILES:
            candidates = [m for m in entries if m.filename == BASE+name]
            if len(candidates) != 1 or not 0 < candidates[0].file_size <= LIMIT:
                raise ValueError("Expected one bounded member")
            data = z.read(candidates[0])
            expected = blob(repo, old, name)
            row = {"match": data == expected, "git_sha256": hashlib.sha256(expected).hexdigest(),
                   "archive_sha256": hashlib.sha256(data).hexdigest()}
            if data != expected:
                result["status"] = "MISMATCH"
            else:
                summary = describe(name, data)
                row["summary"] = summary
                row["mentions_not_in_main_probe"] = sorted(
                    set(summary["mentioned"]) - set(baseline["mentioned"]))
            result["files"][name] = row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--tip", default="HEAD", help="Full 40-digit local Git commit, default HEAD")
    args = parser.parse_args()
    try:
        result = compare(args.archive, args.repo, args.tip)
    except (OSError, ValueError, SyntaxError, RuntimeError, EOFError, subprocess.SubprocessError,
            zipfile.BadZipFile, OverflowError) as exc:
        result = dict(schema="halveth.history.v1", status="INCOMPLETE", reason=type(exc).__name__)
    print(json.dumps(result, sort_keys=True, indent=2))
    return {"MATCH": 0, "MISMATCH": 1, "INCOMPLETE": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

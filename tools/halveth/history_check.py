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


class Incomplete(ValueError):
    """Fixed status codes only. No path, branch or stderr in the public record."""


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    try:
        return subprocess.run(
            ["git", "--no-pager", "-c", "core.fsmonitor=false", "-C", os.fspath(repo), *args],
            env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True,
        ).stdout
    except subprocess.TimeoutExpired as exc:
        raise Incomplete("GIT_TIMEOUT") from exc
    except OSError as exc:
        raise Incomplete("GIT_UNAVAILABLE") from exc
    except subprocess.CalledProcessError as exc:
        if args[0] == "rev-parse":
            code = "LOCAL_MAIN_UNAVAILABLE" if args[-1].startswith("refs/heads/main") else "LOCAL_TIP_UNAVAILABLE"
        else:
            code = "MAIN_PROBE_UNAVAILABLE" if args[-1].endswith("/" + MAIN) else "TIP_BLOB_UNAVAILABLE"
        raise Incomplete(code) from exc


def blob(repo, commit, name):
    ref = commit + ":" + BASE + name
    size = int(git(repo, "cat-file", "-s", ref))
    if not 0 < size <= LIMIT or git(repo, "cat-file", "-t", ref).strip() != b"blob":
        raise Incomplete("INVALID_GIT_BLOB")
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
    archive = Path(archive)
    tip = tip.strip()
    if not re.fullmatch(r"HEAD|[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", tip):
        raise Incomplete("INVALID_TIP")
    old, main = [git(repo, "rev-parse", "--verify", ref+"^{commit}").decode().strip()
                 for ref in (tip, "refs/heads/main")]
    baseline = describe(MAIN, blob(repo, main, MAIN))
    result = dict(schema="halveth.history.v1", status="MATCH", main_probe=baseline, files={},
                  semantic_equivalence="UNKNOWN", archive_code_executed=False,
                  main_source="refs/heads/main", live_remote=False,
                  scope="Four named files only. Mentions include comments and literals.")
    if not archive.is_file():
        raise Incomplete("ARCHIVE_MISSING")
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        for name in FILES:
            candidates = [m for m in entries if m.filename == BASE+name]
            if len(candidates) != 1:
                raise Incomplete("DUPLICATE_MEMBER" if candidates else "MEMBER_MISSING")
            if not 0 < candidates[0].file_size <= LIMIT:
                raise Incomplete("MEMBER_SIZE_INVALID")
            data = z.read(candidates[0])
            expected = blob(repo, old, name)
            row = {"match": data == expected, "git_sha256": hashlib.sha256(expected).hexdigest(),
                   "archive_sha256": hashlib.sha256(data).hexdigest()}
            if data != expected:
                result["status"] = "MISMATCH"
                row["crlf_normalized_equal"] = data.replace(b"\r\n", b"\n") == expected.replace(b"\r\n", b"\n")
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
    parser.add_argument("--tip", default="HEAD", help="Full local Git commit, default HEAD")
    args = parser.parse_args()
    try:
        result = compare(args.archive, args.repo, args.tip)
    except Incomplete as exc:
        result = dict(schema="halveth.history.v1", status="INCOMPLETE", reason=str(exc))
    except (OSError, ValueError, SyntaxError, RuntimeError, EOFError, subprocess.SubprocessError,
            zipfile.BadZipFile, OverflowError) as exc:
        result = dict(schema="halveth.history.v1", status="INCOMPLETE", reason=type(exc).__name__)
    print(json.dumps(result, sort_keys=True, indent=2))
    return {"MATCH": 0, "MISMATCH": 1, "INCOMPLETE": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

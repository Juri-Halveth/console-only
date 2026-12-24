"""Check one successful original review-status response against its dispatch pin.

The caller verifies the original binding and exit code. This parser never runs
the supplied declaration, a model, Git, or NOVA. A match only concerns this
readback. It does not update the baseline or authenticate arbitrary transcripts.
"""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import sys


MAX_ROUTER = 1024 * 1024
MAX_REPLY = 16384


def review_pin(declaration):
    # A private copy leaves the regular inventory untouched. Only the literal
    # binding is needed here, not the profile's Git and filesystem observations.
    spec = spec_from_file_location("_readback_runtime", Path(__file__).with_name("runtime.py"))
    runtime = module_from_spec(spec)
    spec.loader.exec_module(runtime)
    runtime.git = lambda *args: None
    runtime.measure = lambda path: {}
    runtime._ai_file = lambda path: "NOT_TESTED"
    return runtime.profile(declaration, "review-status").get("review_pin")


def unique(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("duplicate key")
    return value


def check(packet):
    original, separator, response = packet.partition(b"\0")
    if (not separator or not original or b"\0" in response
            or len(original) > MAX_ROUTER or len(response) > MAX_REPLY):
        return 2
    try:
        # Adapter local_status prints the workspace and exactly one RESULT.
        # The unpinned learning-card variant also says NOVA_READBACK.
        lines = response.decode("utf-8").splitlines()
        if (len(lines) != 2 or not lines[0].startswith("NOVA WORKSPACE: ")
                or not lines[0].removeprefix("NOVA WORKSPACE: ").strip()
                or not lines[1].startswith("RESULT: ")):
            return 2
        value = json.loads(lines[1].removeprefix("RESULT: "), object_pairs_hook=unique)
        if (not isinstance(value, dict) or set(value) != {"status", "source_id", "sha256"}
                or not all(isinstance(item, str) for item in value.values())
                or not re.fullmatch(r"src_[a-f0-9]{20}", value["source_id"])
                or not re.fullmatch(r"[a-f0-9]{64}", value["sha256"])):
            return 2
        pin = review_pin(original.decode("utf-8"))
        if not pin:
            return 2
        return 0 if value["status"] == "NOVA_READBACK" and value["sha256"] == pin else 1
    except (ValueError, RecursionError, OSError, ImportError, SyntaxError):
        return 2


def main():
    result = check(sys.stdin.buffer.read(MAX_ROUTER + MAX_REPLY + 2))
    print(("AI review NOVA_READBACK · Review-Pin stimmt überein",
           "AI review DIVERGED · Status oder Review-Pin weicht ab",
           "AI review UNKNOWN · Bindung oder Rückleseergebnis unvollständig")[result])
    return result


if __name__ == "__main__":
    sys.exit(main())

"""Local Quantus audit to Fegefeuer ledger. Only recorded SHA-256 values are payloads.

Run with python -I bridge.py /path/to/audit.json. Use --fegefeuer only for
a trusted copy of the three source modules. No network or artifact execution.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
MODULES = ("fegefeuer_core", "evidence", "occurrences")
EXE = "lucineta-quantus-windows-x64.exe"
PAIR = (EXE, "components.json")
SOURCES = {
    "website": {*PAIR, "home", "station", "SHA256SUMS.txt", "freigabe.wasm",
                "lucineta-quantus-linux-x64.tar.gz", "lucineta-quantus-source.zip"},
    "candidate": set(PAIR),
    "github-api": {"chain", "quantus-miner", "quantus-cli"},
}
LIMIT = 1024 * 1024


def check(ok):
    if not ok:
        raise ValueError("Invalid Quantus audit observation")


def unique(pairs):
    check(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def timestamp(value):
    check(isinstance(value, str))
    stamp = datetime.fromisoformat(value)
    check(stamp.tzinfo is not None)
    return stamp


def comparison(artifacts, name):
    web, local = ({a["sha256"] for a in artifacts if a["id"] == name and a["source"] == key}
                  for key in ("website", "candidate"))
    if not web or not local:
        return "UNKNOWN"
    if len(web) > 1 or len(local) > 1:
        return "AMBIGUOUS"
    return "SAME_REPORTED_SHA256" if web == local else "DIFFERENT_REPORTED_SHA256"


def convert(raw, ledger):
    check(len(raw) <= LIMIT)
    audit = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    check(type(audit) is dict and audit.get("schema") == "halveth.quantus.audit.v1")
    rows = audit["artifacts"]
    check(type(rows) is list and 0 < len(rows) <= 512)
    if "channel" in audit:
        check(audit["channel"]["artifacts"] == rows)
    first, last = timestamp(audit["started_at"]), timestamp(audit["checked_at"])
    run = hashlib.sha256(raw).hexdigest()
    scope = "station-observations"
    records, payloads, observed, sizes = [], {}, {}, {}
    for i, row in enumerate(rows):
        check(type(row) is dict and set(row) == {"source", "id", "sha256", "size", "observed_at"})
        name, source = row["id"], row["source"]
        check(name in SOURCES[source] and first <= timestamp(row["observed_at"]) <= last)
        value, size = row["sha256"], row["size"]
        check(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))
        check(type(size) is int and size >= 0 and sizes.setdefault(value, size) == size)
        rid = f"q{run}-{i:03d}"
        records.append(dict(id=rid, scope=scope, claim=name, role="hash_observation",
                            source=source, origin="UNKNOWN", verdict="open",
                            event=row["observed_at"], available=audit["checked_at"]))
        observed[rid] = dict(sha256=value, size=size)
        payloads[rid] = bytes.fromhex(value)
    case = dict(records=records, cutoff=audit["checked_at"], scope=scope)
    result = ledger(case, payloads)
    result["quantus"] = {
        "audit_sha256": run, "observed": observed,
        "website_vs_candidate": {name: comparison(rows, name) for name in PAIR},
        "payload": "32-byte SHA-256 observation, not artifact bytes",
        "event": "observation time", "available": "audit completion",
        "publication_authority": "UNKNOWN", "independent_origins": "UNKNOWN",
    }
    return result


def write_once(path, ledger):
    with path.open("rb") as stream:
        result = convert(stream.read(LIMIT+1), ledger)
    encoded = json.dumps(result, indent=2, allow_nan=False, sort_keys=True) + "\n"
    target = path.with_name("occurrences.json")
    with target.open("x", encoding="utf-8", newline="\n") as out:
        out.write(encoded)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--fegefeuer", type=Path, default=HERE / "fegefeuer")
    args = parser.parse_args()
    base = args.fegefeuer.resolve()
    try:
        if not all((base / (key + ".py")).is_file() for key in MODULES):
            raise ImportError("Missing Fegefeuer sources")
        sys.path.insert(0, str(base))
        try:
            from occurrences import ledger
        finally:
            sys.path.pop(0)
        if not all(Path(sys.modules[key].__file__).resolve() == base / (key + ".py") for key in MODULES):
            raise ImportError("Wrong source")
        print(write_once(args.audit, ledger))
    except (ValueError, KeyError, TypeError, RecursionError, OSError, ImportError, OverflowError) as exc:
        sys.exit(f"Occurrence bridge failed ({type(exc).__name__})")


if __name__ == "__main__":
    main()

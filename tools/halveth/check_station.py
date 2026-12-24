"""Connect the installed Station to the occurrence ledger, preserving partial results."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def read_job(data, now):
    """Use a small non-sensitive subset of a local RTX status. Check its own clock."""
    unknown = {"status": "UNKNOWN", "method": "local_rtx", "scope": "PC only"}
    if not data or len(data) > 32768:
        return unknown
    try:
        job = json.loads(data)
        stamp = datetime.fromisoformat(job["utc"])
        delta = (now - stamp).total_seconds()
        jobs, rate = job["active_jobs"], job["gpu_hs"]
        if (type(jobs) is not int or jobs < 0 or type(rate) not in (int, float)
                or not math.isfinite(rate) or rate < 0 or not -5 <= delta <= 30
                or job["freshness"] != "FRESH"):
            return unknown
        active = jobs > 0 and rate > 0 and job["reported_state"] == "MINING"
        target = job.get("reward_target_match")
        return dict(unknown, status="ACTIVE" if active else "NOT_CONFIRMED",
                    reported_at=stamp.isoformat(), active_jobs=jobs, gpu_hs=rate,
                    reward_target_match=target if type(target) is bool else None)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        return unknown


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--web", action="store_true")
    scope.add_argument("--full", action="store_true")
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.interactive and not args.full:
        parser.error("--interactive braucht --full")
    # These are explicit, local source directories, never a module from the cwd.
    station = Path(os.environ.get("HALVETH_STATION_PATH") or HERE/"station").resolve()
    kernel = Path(os.environ.get("HALVETH_FEGEFEUER") or HERE/"fegefeuer").resolve()
    if not all(p.is_file() for p in (station/"audit.py", kernel/"occurrences.py")):
        parser.error("Station oder Fegefeuer fehlt. Siehe BETRIEB.md")
    sys.path[:0] = [str(HERE), str(station), str(kernel)]
    import audit
    import bridge
    from occurrences import ledger
    job = read_job(sys.stdin.buffer.read(32769), datetime.now(timezone.utc)) if args.full else None
    report = audit.audit(full=args.full, interactive=args.interactive, require_plan=True)
    if job is not None:
        report["pc_rtx_snapshot"] = job
        # The PC can report an active job without proving its template is current.
        report["limits"]["miner_job"] = "CURRENT_TEMPLATE_UNKNOWN"
        if job.get("reward_target_match") is False:
            report["checks"].append(dict(id="pc.reward_target", status="FAIL",
                                         detail="RTX meldet ein abweichendes Ziel"))
            report["status"] = "FAIL"
    base = Path(os.environ.get("HALVETH_LOCAL_STATE") or Path.home()/".halveth-local-runs")
    outcome = {"ledger": "UNKNOWN", "station": report["status"], "status": report["status"]}
    try:
        audit.save(report)
        path = base / report["receipt"]
        dest = bridge.write_once(path, ledger)
        record = json.loads(dest.read_bytes())
        outcome.update(ledger="PASS", observations=len(record["occurrences"]),
                       distinct_digests=len(record["blobs"]), lost=record["metrics"]["lost_ids"])
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
        outcome.update(error=type(exc).__name__)
        if outcome["status"] == "PASS":
            outcome["status"] = "UNKNOWN"
    if args.json:
        print(json.dumps({"audit": report, "result": outcome}, ensure_ascii=True, allow_nan=False))
    else:
        for c in report["checks"]:
            print(c["status"].ljust(7), c["id"], c["detail"])
        if job is not None:
            print("RTX-Meldung vor der Netzprüfung", job["status"], job.get("reported_at", ""),
                  "| Aktualität der Mining-Vorlage offen")
        print("Webplan", report["publish_plan"]["action"], "| kein Upload")
        print("Fegefeuer", outcome["ledger"], "| Beobachtungen", outcome.get("observations", "?"),
              "| verschiedene Hashwerte", outcome.get("distinct_digests", "?"))
        print("Gesamt", outcome["status"], "| Beleg",
              base/report["receipt"] if report.get("receipt") and (base/report["receipt"]).is_file() else "fehlt")
    return audit.CODES[outcome["status"]]


if __name__ == "__main__":
    raise SystemExit(main())

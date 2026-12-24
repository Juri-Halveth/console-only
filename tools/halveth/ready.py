"""Lokale Voraussetzungen prüfen. Die Bash-Definition auf stdin ist nur Text."""
import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runtime as rt
sys.path.pop(0)
URL = "https://api.github.com/repos/Juri-Halveth/halveth-forschungslabor/git/ref/heads/main"
ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError)


class Fixed(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def online():
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "HALVETH-ready", "Cache-Control": "no-cache"})
        with urllib.request.build_opener(Fixed()).open(req, timeout=8) as r:
            if r.status != 200 or r.geturl() != URL:
                return None
            obj = json.loads(r.read(65536))
        commit = obj["object"]
        if (obj["ref"] == "refs/heads/main" and commit["type"] == "commit"
                and re.fullmatch("[0-9a-f]{40}", commit["sha"])):
            return commit["sha"]
    except ERRORS + (http.client.HTTPException,):
        pass
    return None


def history(kind):
    try:
        d = rt.latest_album() if kind == "album" else max(
            rt.STATE.glob("*-" + kind + "-*"), key=lambda p: p.name)
        if d is None:
            return "offen"
        stamp = datetime.strptime(d.name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        if kind == "album":
            raw = (d / "manifest.json").read_bytes()
            if rt.sha(raw) != (d / "manifest.sha256").read_text("ascii").strip():
                return "Manifest abweichend"
            data = json.loads(raw)
            if data["schema"] != "halveth.album.delta.v1" or data["status"] != "VERIFIED":
                return "unvollständig"
        else:
            data = json.loads((d / "audit.json").read_bytes())
            if data["schema"] != "halveth.quantus.audit.v1" or data["status"] not in ("PASS", "FAIL", "UNKNOWN"):
                return "unvollständig"
            stamp = datetime.fromisoformat(data["checked_at"])
        age = (datetime.now(timezone.utc) - stamp).total_seconds()
        mode = data["mode"] + " " if data.get("mode") in ("web", "full") else ""
        return f"{mode}{data['status']} vor {int(age // 60)} min" if age >= 0 else "Uhrzeit prüfen"
    except ERRORS:
        return "offen"


def tools():
    missing = [x for x in ("git", "bash", "ssh") if not shutil.which(x)]
    if sys.version_info < (3, 11):
        missing.append("Python 3.11+")
    try:
        subprocess.run(["node", "-e", "process.exit(typeof WebSocket==='function'?0:2)"], timeout=4,
                       stdin=subprocess.DEVNULL, capture_output=True, check=True,
                       env={k:v for k,v in os.environ.items() if not k.startswith("NODE_")})
    except (OSError, subprocess.SubprocessError):
        missing.append("Node.js mit WebSocket")
    return missing


def run(source, remote=False):
    issues = []
    def line(state, message, follow="halveth status --bindings"):
        print(("OK", "ABWEICHUNG", "OFFEN")[state], message)
        if state:
            issues.append((state, follow))

    missing = tools()
    line(2 if missing else 0, "Werkzeuge fehlen: " + ", ".join(missing) if missing else "Python, Git, Bash, Node.js/WSS und SSH lokal")
    line(0 if rt.STATE.is_dir() and os.access(rt.STATE, os.W_OK) else 2, "Belegordner · Schreibrecht geschätzt")
    try:
        routes = rt.bindings(source)
        base = json.loads((rt.STATE / "bindings-v1.json").read_bytes())
        statuses = [v["status"] for v in rt.compare(routes, base).values()]
        ext, pinned = rt.extension(), rt.extension_reference(base)
        diff = statuses.count("DIVERGED")
        gaps = sum(s in ("UNKNOWN", "MISSING") for s in statuses)
        known = ext and pinned and all(ext.values()) and all(pinned.values())
        changed = known and ext != pinned
        line(1 if diff or changed else 2 if gaps or not known else 0,
             f"Router {len(statuses)} Namen, {diff} geändert, {gaps} offen · Erweiterung {'abweichend' if changed else 'verglichen' if known else 'offen'}")
        publishers = sum("sha256" in row for row in rt.publishers(routes).values())
        line(0 if publishers == len(rt.PUBLISH) else 2, f"Publisher {publishers}/{len(rt.PUBLISH)} lesbar · Zugang ungeprüft")
        q = rt.profile(source, "qwen")["status"]
        review = rt.profile(source, "review-status")
        deps = review.get("review_requirements", {}).get("checks", {})
        ok = q == review.get("adapter_status") == "PINNED_HISTORICAL" and deps and set(deps.values()) == {"PRESENT"}
        line(1 if "DIVERGED" in (q, review["status"]) else 0 if ok else 2,
             f"Qwen {q} · NOVA-Voraussetzungen, Review ungeprüft", "halveth ai review-status")
    except ERRORS:
        line(2, "Router oder Erstbeobachtung unvollständig")
    station = rt._local_path(os.getenv("HALVETH_STATION_PATH") or rt.HERE / "station")
    ledger = rt._local_path(os.getenv("HALVETH_FEGEFEUER") or rt.HERE / "fegefeuer")
    files = [rt.HERE / "check_station.py", station / "audit.py", ledger / "occurrences.py"]
    line(0 if all(p.is_file() for p in files) else 2, "Quantus-Audit und Belegmodul · Dateipräsenz", "halveth quantus audit --web")
    try:
        album, lab = rt.projects()
        for title, root in (("Album", album), ("Labor", lab)):
            repo = rt.album_repository(root) if title == "Album" else rt.repository(root)
            state = repo["status"]
            line({"CURRENT": 0, "DIVERGED": 1}.get(state, 2), f"{title} lokal {state} · {rt.comparison_label(repo)}",
                 "Album-Änderungen mit dem letzten Sichtungsbeleg vergleichen (halveth vier-filme sichten)" if title=="Album" and state=="DIRTY" else "halveth status --bindings")
        if remote:
            head, live = repo.get("head"), online()
            line(0 if head and head == live else 2,
                 f"Labor HEAD {(head or '?')[:12]} · GitHub main {(live or '?')[:12]}", "halveth status --historie")
    except ERRORS:
        line(2, "Projektpfade ungeklärt")
    print("HISTORISCH · Album-Manifest", history("album"), "· Quantus", history("quantus"))
    result, command = min(issues, key=lambda x:x[0], default=(0, "halveth quantus audit --web"))
    print("Nur lokale Voraussetzungen · nächster Schritt:", command)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--online", action="store_true", help="Labor mit öffentlichem GitHub-main vergleichen")
    args = cli.parse_args()
    sys.exit(run(sys.stdin.buffer.read().decode("utf-8", "replace"), args.online))

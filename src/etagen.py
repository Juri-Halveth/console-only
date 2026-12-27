"""Read bounded, curated observation notes. Never starts a recorder."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
LIMIT = 128 * 1024
LAYERS = ["Anzeige", "Bericht", "Prozess", "Verbindung", "Paket", "Inhalt"]
STATES = {"OBSERVED", "USER_REPORTED", "UNKNOWN", "OBSERVATION_GAP"}
FIELDS = {"id", "layer", "at", "state", "source", "cluster", "title", "fact", "limit", "trigger"}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def distinct(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Doppelter JSON-Schlüssel")
        result[key] = value
    return result


def line(s, limit):
    require(type(s) is str and 0 < len(s) <= limit and s == s.strip()
            and all(unicodedata.category(c) not in {"Cf", "Cc", "Cs", "Zp", "Zl"} for c in s),
            "Ungültiger oder zu langer Text")


def read(path):
    require(path.is_file(), "Eingabe muss eine Datei sein")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "Maximal 128 KiB")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=distinct)
    except RecursionError as exc:
        raise ValueError("JSON zu tief verschachtelt") from exc
    require(type(data) is dict and set(data) == {"schema", "question", "clock", "points"}
            and data["schema"] == "halveth.etagen.v1", "Schema passt nicht")
    line(data["question"], 110)
    line(data["clock"], 80)
    rows = data["points"]
    require(type(rows) is list and 1 <= len(rows) <= 48, "1 bis 48 Punkte erforderlich")
    ids = set()
    for row in rows:
        require(type(row) is dict and FIELDS <= set(row) <= FIELDS | {"end", "frame"},
                "Unerwartete oder fehlende Felder")
        for field in FIELDS - {"layer", "at"}:
            line(row[field], {"title": 65, "source": 105, "cluster": 48}.get(field, 320))
        key = row["id"]
        require(re.fullmatch("[a-z][a-z0-9-]{0,31}", key) and key not in ids, "Punkt-ID ungültig oder doppelt")
        ids.add(key)
        require(type(row["layer"]) is int and 0 <= row["layer"] < len(LAYERS), "Etage ungültig")
        require(row["state"] in STATES, "Status ungültig")
        gap = row["state"] == "OBSERVATION_GAP"
        require(("end" in row) == gap, "Nur eine Lücke benötigt ein Ende")
        for field in ("at", "end") if gap else ("at",):
            # Integer milliseconds after local midnight, same day. None is unplaced.
            t = row[field]
            require((t is None and not gap) or (type(t) is int and 0 <= t < 86400000),
                    "Zeit außerhalb des Tages oder unzulässiger Typ")
        if gap:
            require(row["end"] > row["at"], "Lückenende muss später liegen")
        if "frame" in row:
            f = row["frame"]
            require(row["layer"] == 4 and row["state"] == "OBSERVED" and type(f) is dict
                    and set(f) == {"total", "encrypted"} and all(type(n) is int for n in f.values())
                    and 1 <= f["encrypted"] <= 16640 and f["total"] == 59 + f["encrypted"],
                    "Dieses Modell benötigt genau einen passenden Datensatz ohne weitere Header")
    return data, sha256(raw).hexdigest()


def prepare(path=None):
    data, digest = read(path if path is not None else HERE / "etagen-demo.json")
    return dict(data, layers=LAYERS, digest=digest,
                origin="Synthetisches Beispiel" if path is None else "Lokale Notizen",
                evidence="DECLARED_NOT_VERIFIED")


def render(data):
    template = (HERE / "etagen.html").read_text(encoding="utf-8")
    token = "@@DATA@@"
    require(template.count(token) == 1, "Vorlage ungültig")
    value = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(token, value).encode("utf-8")


def time_label(ms):
    if ms is None:
        return "Zeit offen"
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", type=Path, help="Lokale JSON-Notizen statt Demo")
    parser.add_argument("--punkt", help="Wartepunkt nach ID")
    parser.add_argument("--stand", help="Nur denselben SHA-256-Stand fortsetzen")
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="Übergabe für lokale Werkzeuge")
    fmt.add_argument("--html", type=Path, help="Neue interaktive Offline-Datei schreiben")
    fmt.add_argument("--vorlage", action="store_true", help="Synthetisches Eingabeformat")
    args = parser.parse_args(argv)
    data = prepare(args.input)
    require(args.stand is None or args.stand == data["digest"], "Stand abweichend, neue Fassung separat prüfen")
    if args.vorlage:
        require(args.input is None and args.punkt is None and args.stand is None, "Vorlage nur separat")
        print((HERE / "etagen-demo.json").read_text(encoding="utf-8"), end="")
        return 0
    if args.punkt is not None:
        require(args.html is None, "HTML enthält die ganze Spur. Punkt per #id aufrufen.")
        data["points"] = [p for p in data["points"] if p["id"] == args.punkt]
        require(data["points"], "Wartepunkt unbekannt")
    if args.html:
        require(args.html.suffix.lower() == ".html", "Ziel muss auf .html enden")
        blob = render(data)
        with args.html.open("xb") as target:
            target.write(blob)
        print(args.html.resolve().as_uri())
    elif args.json:
        print(json.dumps(data, ensure_ascii=True, indent=2))
    else:
        print(data["origin"], "|", data["clock"], "| Angaben aus Notizen")
        print(data["question"])
        for p in data["points"]:
            t = time_label(p["at"])
            if "end" in p:
                t += " bis " + time_label(p["end"])
            print(f'\n[{p["id"]}] {LAYERS[p["layer"]]} · {t} · {p["state"]} · {p["title"]}')
            print("  " + p["fact"])
            print("  Quelle  " + p["source"] + " · " + p["cluster"])
            print("  Grenze  " + p["limit"])
            print("  Weiter  " + p["trigger"])
        print("\nFortsetzen mit denselben Eingabedaten und --punkt ID --stand " + data["digest"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        sys.exit(f"Etagen · {exc}")

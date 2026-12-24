"""Vergleicht lokale Windows-Minerdateien mit der Station. Kein Prozesszugriff."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

NAMES = {"quantus-miner-windows-v4.2.1.exe", "quantus-miner-windows-x86_64.exe"}
# Bind the comparison to v4.2.1 even if a future Station changes WINDOWS_MINER.
PIN = "a1fcb1490d4e4a2bc9731d8cd7552a4d8a3d972583a4f2fcf65b538125792979"
SKIP = {"chains", "chain", "chaindata", "db", "db_full", "db_archive", "paritydb",
        "rocksdb", "keystore", "network", "logs", "node_modules", ".git"}
LIMIT = 2048


def local(value):
    name = os.fspath(value)
    if os.name == "nt":
        name = re.sub(r"^/([a-zA-Z])/", r"\1:/", name)
    p = Path(name)
    if not p.is_absolute() or ".." in p.parts or p.as_posix().startswith("//"):
        raise ValueError
    if os.name == "nt" and any(":" in x or x.endswith((".", " ")) for x in p.parts[1:]):
        raise ValueError
    return p


def check(path):
    for p in (*reversed(path.parents), path):
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError
    return st


def read(path, metadata=False):
    """Bound the read and compare the open handle with the path before and after."""
    initial = check(path)
    if not stat.S_ISREG(initial.st_mode) or initial.st_size > (512 << 10 if metadata else 128 << 20):
        raise ValueError
    with path.open("rb") as f:
        opened = os.fstat(f.fileno())
        if not os.path.samestat(initial, opened) or initial.st_size != opened.st_size:
            raise ValueError
        remaining = opened.st_size
        digest, raw = hashlib.sha256(), bytearray()
        while remaining:
            part = f.read(min(remaining, 1 << 20))
            if not part:
                raise ValueError
            remaining -= len(part)
            if metadata:
                raw.extend(part)
            else:
                digest.update(part)
        for st in (opened, os.fstat(f.fileno()), check(path)):
            if (not os.path.samestat(initial, st) or initial.st_size != st.st_size
                    or initial.st_mtime_ns != st.st_mtime_ns):
                raise ValueError
    return bytes(raw) if metadata else digest.hexdigest()


def reference():
    """Read the sealed constant as data. Never execute a configured module."""
    station = local(os.getenv("HALVETH_STATION_PATH") or Path(__file__).parent / "station")
    receipt = json.loads(read(station / "release.json", True))
    code = read(station / "chain.py", True)
    if hashlib.sha256(code).hexdigest() != receipt["files"]["station/chain.py"]:
        raise ValueError
    pins = re.findall(rb'(?m)^WINDOWS_MINER *= *"([0-9a-f]{64})"\r?$', code)
    if pins != [PIN.encode("ascii")]:
        raise ValueError
    return PIN


def candidates(filename):
    if filename:
        p = local(filename)
        if p.name.casefold() not in NAMES:
            raise ValueError
        return [p], False
    root = local(os.environ["HALVETH_PROJECTS"]).parent / "50_RUNTIME" / "QUANTUS_MAINNET"
    queue, found, partial = [(root, 0)], [], False
    remaining = LIMIT
    while queue:
        folder, depth = queue.pop(0)
        try:
            check(folder)
            with os.scandir(folder) as entries:
                for e in entries:
                    remaining -= 1
                    if remaining < 0:
                        return found, True
                    name = e.name.casefold()
                    if name in NAMES:
                        if len(found) >= 8:
                            return found, True
                        found.append(Path(e.path))
                    elif depth < 4 and name not in SKIP and e.is_dir(follow_symlinks=False):
                        queue.append((Path(e.path), depth + 1))
        except (OSError, ValueError):
            partial = True
    return sorted(found), partial


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("datei", nargs="?", help="Absoluter lokaler Pfad zur Windows-Minerdatei")
    filename = cli.parse_args(argv).datei
    print("Nur Datei auf Datenträger · laufender Prozess ungeprüft · Windows x86_64 v4.2.1")
    try:
        expected = reference()
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        print("OFFEN Stationsreferenz fehlt oder weicht ab.")
        expected = None
    try:
        files, partial = candidates(filename)
    except (OSError, ValueError, KeyError):
        files, partial = [], True
    if not files:
        print("OFFEN Keine passende Datei. Absoluten Pfad zu quantus-miner-windows-v4.2.1.exe oder quantus-miner-windows-x86_64.exe angeben.")
        return 2
    mismatch = False
    for i, path in enumerate(files, 1):
        try:
            value = read(path)
            status = "OFFEN" if not expected else "OK" if value == expected else "ABWEICHUNG"
            mismatch |= status == "ABWEICHUNG"
            print(status, i, path.name, "SHA-256", value)
        except (OSError, ValueError):
            print("OFFEN", i, path.name, "nicht stabil lesbar oder verknüpft")
            partial = True
    if partial:
        print("OFFEN Suche oder Messung unvollständig.")
    return 1 if mismatch else 2 if partial or not expected else 0


if __name__ == "__main__":
    raise SystemExit(main())

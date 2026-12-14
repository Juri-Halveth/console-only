"""Garden research sidecar for one frozen, offline Linux queue. No ledger rewrite."""

import fcntl, hashlib, json, os, platform, shutil, subprocess as sp, sys, time
from pathlib import Path
from garden_jobs import _bytes, _hash, _now

MIB = 1024**2


def digest(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def save(p, obj):
    t = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    with t.open("wb") as f:
        f.write(_bytes(obj) + b"\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(t, p)


def require(cond, why):
    if not cond:
        raise ValueError(why)


def git(root, *cmd):
    return sp.check_output(["git", "-C", root, *cmd])


def source(root, folder):
    return dict(
        commit=git(root, "rev-parse", "HEAD").decode().strip(),
        delta=_hash(git(root, "diff", "--binary", "HEAD", "--", folder)),
        files={
            str(f.relative_to(root)): digest(f)
            for f in sorted((root / folder).glob("*"))
            if f.suffix in (".py", ".h")
        },
    )


def hardware():
    cpu = Path("/proc/cpuinfo").read_text()
    return dict(
        kernel=platform.release(),
        machine=platform.machine(),
        cpu=next(
            s.split(":")[-1].strip()
            for s in cpu.splitlines()
            if s.startswith("model name")
        ),
        python=sys.version,
        threads=1,
    )


def queue(root, cfg):
    lab = Path(cfg["lab"])
    frozen = Path(cfg["frozen"])
    plan = load(frozen / "plan.json")
    require(digest(frozen / "plan.json") == cfg["plan_sha256"], "Plan geändert")
    proposal = Path(cfg["proposal"])
    require(digest(proposal) == cfg["proposal_sha256"], "Vorschlag geändert")
    raw = load(proposal)
    require(
        raw["variant"] in ("shortest_first", "low_pivot")
        and raw["decision"] == "PROPOSED",
        "Ungültiger Vorschlag",
    )
    tools = cfg["tools"]
    hashes = {k: digest(f) for k, f in tools.items()}
    require(hashes == cfg["tool_hashes"], "Werkzeugbindung geändert")
    require(
        digest(cfg["historical"]) == cfg["historical_sha256"],
        "Historische Herleitung geändert",
    )
    src = dict(console=source(root, "src"), lab=source(lab, "mathematikraum/sat"))
    common = dict(
        schema="halveth.garden.sat-job.v1",
        purpose="paired verified runtime and complete proof chain",
        hardware=hardware(),
        sources=src,
        tools=tools,
        tool_hashes=hashes,
        plan=cfg["plan_sha256"],
        dependencies={
            "proposal": cfg["proposal_sha256"],
            "original_certificate": cfg["historical_sha256"],
            "gate": cfg["gate_sha256"],
        },
        model=raw["bindings"]["digest"],
        context=raw["bindings"]["context"],
        prompt=raw["bindings"]["prompt_sha256"],
        ordering=raw["variant"],
        seed=plan["solver_seed"],
        budget={k: v for k, v in plan.items() if k not in ("cases", "variants")},
        worker=str(lab / "mathematikraum/sat/trial.py"),
        gpu=0,
        historical=cfg["historical"],
        old_augmented=cfg["old_augmented"],
    )
    require(digest(cfg["gate"]) == cfg["gate_sha256"], "Native Kontrollen geändert")
    dev = {"name": "0009", "sha256": cfg["original_sha256"], "expected": "UNSAT"}
    jobs = []
    for row in [dev, *plan["cases"]]:
        is_dev = row is dev
        path = Path(cfg["original"]) if is_dev else frozen / (row["name"] + ".cnf")
        require(digest(path) == row["sha256"], "CNF geändert")
        arms = (
            ["cms", "augmented", "parameters", "cms-xor", "stable", "off", "candidate"]
            if is_dev
            else plan["variants"]
        )
        for rep in range(plan["repetitions"]):
            for arm in arms if rep % 2 == 0 else arms[::-1]:
                jobs.append(
                    dict(
                        common,
                        case=row["name"],
                        expected=row["expected"],
                        input=str(path),
                        sha256=row["sha256"],
                        repetition_id=rep,
                        variant=arm,
                        partition="development" if is_dev else "holdout",
                    )
                )
        if is_dev:
            jobs.append(
                dict(
                    jobs[-1],
                    variant="cms-frat",
                    repetition_id=0,
                    partition="proof diagnostic",
                )
            )
    return jobs


def key(job):
    return _hash(_bytes(job))


def label(j):
    return f"{j['case']}/{j['variant']}/{j['repetition_id'] + 1}"


def inventory(d):
    return {
        p.relative_to(d).as_posix(): digest(p)
        for p in sorted(d.rglob("*"))
        if p.is_file() and p != d / "complete.json"
    }


def bound_result(attempt, j, status):
    """Apply the same binding to new and cached receipts, including timeouts."""
    try:
        result = load(attempt / "result.json")
        return (
            isinstance(result, dict)
            and result.get("execution") == status
            and result.get("source") == j["sha256"]
            and result.get("variant") == j["variant"]
            and isinstance(result.get("decision"), str)
        )
    except (OSError, ValueError):
        return False


def valid(attempt, j):
    try:
        mark = load(attempt / "complete.json")
        return (
            mark["key"] == key(j)
            and load(attempt / "job.json") == j
            and mark["outputs"] == inventory(attempt)
            and mark["execution"] in ("DONE", "TIMEOUT")
            and bound_result(attempt, j, mark["execution"])
            and load(attempt / "end.json")["execution"] == mark["execution"]
        )
    except (ValueError, OSError, KeyError):
        return False


def stop(unit):
    sp.run(
        ["systemctl", "--user", "stop", unit],
        timeout=8,
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    )


def watch(d, j, unit, pause, notify):
    b = j["budget"]
    deadline = time.monotonic() + b["wall_s"]
    cmd = [
        "systemd-run",
        "--user",
        "--quiet",
        "--wait",
        "--collect",
        "--pipe",
        "--unit=" + unit,
        "--slice=halveth-check.slice",
        "--working-directory=" + str(d),
    ]
    for prop in [
        "KillMode=control-group",
        "TimeoutStopSec=1s",
        "TasksMax=32",
        "MemorySwapMax=0",
        "MemoryMax=" + str(b["memory_mib"]) + "M",
        "LimitFSIZE=" + str(b["proof_mib"] * MIB),
        "LimitCORE=0",
        "RuntimeMaxSec=" + str(b["wall_s"]) + "s",
    ]:
        cmd.extend(["-p", prop])
    cmd.extend(
        [
            "/usr/bin/taskset",
            "-c",
            str(b["cpu"]),
            j["tools"]["python"],
            "-B",
            j["worker"],
        ]
    )
    save(d / "command.json", cmd)
    execution = None
    last = None
    with (d / "worker.log").open("wb") as log:
        p = sp.Popen(cmd, stdout=log, stderr=sp.STDOUT, stdin=sp.DEVNULL)
        try:
            while p.poll() is None:
                if pause.exists():
                    execution = "INTERRUPTED"
                elif time.monotonic() >= deadline:
                    execution = "TIMEOUT"
                elif shutil.disk_usage(d).free < b["disk_reserve_mib"] * MIB:
                    execution = "DISK_LIMIT"
                for f in d.rglob("*"):
                    if not f.is_file():
                        continue
                    try:
                        size = f.stat().st_size
                    except FileNotFoundError:
                        continue
                    cap = (
                        b["log_mib"]
                        if f.suffix == ".log"
                        else b["certificate_mib"]
                        if f.suffix == ".json"
                        else b["proof_mib"]
                    )
                    if size >= cap * MIB:
                        execution = "FILE_SIZE_LIMIT"
                if (d / "checkpoint.json").is_file():
                    phase = load(d / "checkpoint.json")["phase"]
                    if last != phase:
                        last = phase
                        notify(phase)
                if execution:
                    break
                time.sleep(0.025)
        finally:
            if p.poll() is None:
                stop(unit)
                p.wait(timeout=10)
    if execution is None and p.returncode:
        error = (d / "worker.log").read_text(errors="replace")
        execution = (
            "MEMORY_LIMIT"
            if "oom-kill" in error
            else "TIMEOUT"
            if "timeout" in error.lower() or time.monotonic() >= deadline
            else "FAILED"
        )
    if execution is None and (d / "result.json").is_file():
        try:
            execution = load(d / "result.json")["execution"]
        except (OSError, ValueError, KeyError, TypeError):
            execution = "INVALID_RESULT"
    return execution or "FAILED", p.returncode


def process(base, jobs):
    base.mkdir(parents=True, exist_ok=True)
    pause = base / "pause"
    with (base / "active.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Bereits ein Garden-Lauf aktiv")
        cycle = key([key(j) for j in jobs])
        statepath = base / "status.json"
        previous = load(statepath) if statepath.exists() else {}
        if previous.get("running"):
            old = previous["running"]
            require(
                len(old["id"]) == 64
                and all(v in "0123456789abcdef" for v in old["id"])
                and type(old["attempt"]) is int
                and old["attempt"] > 0,
                "Alte Kennung ungültig",
            )
            expected = (
                "garden-sat-" + old["id"][:20] + "-" + str(old["attempt"]) + ".service"
            )
            require(old["unit"] == expected, "Falscher Unit-Name")
            stop(expected)
            od = base / old["id"] / str(old["attempt"])
            if od.is_dir() and not (od / "complete.json").exists():
                save(
                    od / "interruption.json",
                    dict(at=_now(), execution="INTERRUPTED", cause="controller lost"),
                )
        if pause.exists():
            return 0
        account = base / (cycle + ".time.json")
        used = load(account)["used"] if account.exists() else 0
        limit = jobs[0]["budget"]["cycle_s"]
        start = time.monotonic()
        state = dict(
            schema="halveth.garden.research.1",
            cycle=cycle,
            total=len(jobs),
            last=None,
            running=None,
            verified=0,
            done=0,
            reused=0,
            blocked=[],
            unsat_unverified=0,
            timeouts=[],
            remaining_s=limit,
            next=None,
            phase="CHECK",
            hypothesis="PENDING",
        )

        reserved_until = 0

        def update(phase):
            elapsed = used + time.monotonic() - start
            state.update(
                phase=phase,
                updated=_now(),
                remaining_s=max(0, round(limit - elapsed, 2)),
            )
            # A lost controller cannot reconcile elapsed time. Charge the full
            # attempt on recovery, even if a phase callback saved a later state.
            save(account, {"used": max(elapsed, reserved_until)})
            save(statepath, state)

        summary = []

        def finish(phase):
            save(base / "results.json", dict(cycle=cycle, jobs=summary))
            state["running"] = None
            update(phase)

        for i, j in enumerate(jobs):
            jobid = key(j)
            folder = base / jobid
            folder.mkdir(exist_ok=True)
            state["next"] = label(j)
            attempts = sorted(
                [d for d in folder.iterdir() if d.name.isdigit()],
                key=lambda d: int(d.name),
            )
            d = attempts[-1] if attempts else None
            if d is not None and valid(d, j):
                state["reused"] += 1
            else:
                if pause.exists():
                    finish("PAUSED")
                    return 0
                if shutil.disk_usage(base).free < j["budget"]["disk_reserve_mib"] * MIB:
                    finish("DISK_LIMIT")
                    return 2
                failures = sum(
                    (t / "end.json").exists()
                    and load(t / "end.json")["execution"] not in ("INTERRUPTED", "DONE")
                    for t in attempts
                )
                if failures >= 3:
                    state["blocked"].append([label(j), "retry limit"])
                    continue
                reservation = used + (time.monotonic() - start) + j["budget"]["wall_s"]
                if reservation > limit:
                    finish("BUDGET")
                    return 2
                if d and (d / "complete.json").exists():
                    save(
                        d / "invalidated.json",
                        dict(at=_now(), reason="digest or binding mismatch"),
                    )
                number = 1 if d is None else int(d.name) + 1
                d = folder / str(number)
                d.mkdir()
                unit = "garden-sat-" + jobid[:20] + "-" + str(number) + ".service"
                save(d / "job.json", j)
                state["running"] = dict(
                    id=jobid,
                    label=label(j),
                    unit=unit,
                    attempt=number,
                    previous=number - 1 or None,
                    started=_now(),
                )
                state["next"] = label(jobs[i + 1]) if i + 1 < len(jobs) else None
                save(d / "start.json", state["running"])
                reserved_until = reservation
                update("RUNNING")
                status, rc = watch(d, j, unit, pause, update)
                reserved_until = 0
                has_result = (d / "result.json").is_file()
                if status == "DONE" or (status == "TIMEOUT" and has_result):
                    if not bound_result(d, j, status):
                        status = "INVALID_RESULT"
                save(d / "end.json", dict(at=_now(), execution=status, exit=rc))
                state["running"] = None
                if status != "DONE" and not (status == "TIMEOUT" and has_result):
                    state["blocked"].append([label(j), status])
                    update(status)
                    if status == "INTERRUPTED":
                        state["next"] = label(j)
                        finish("PAUSED")
                        return 0
                    if status == "INVALID_RESULT" or "wrong decision" in (
                        d / "worker.log"
                    ).read_text(errors="replace"):
                        finish("INVALID_RESULT")
                        return 2
                    continue
                save(
                    d / "complete.json",
                    dict(key=jobid, execution=status, outputs=inventory(d)),
                )
            r = load(d / "result.json")
            state["last"] = label(j)
            state["done"] += 1
            state["verified"] += int(
                r["decision"] in ("SAT_MODEL_VERIFIED", "UNSAT_PROOF_VERIFIED")
            )
            state["unsat_unverified"] += int(r["decision"] == "UNSAT_UNVERIFIED")
            if r["execution"] == "TIMEOUT":
                state["timeouts"].append(label(j))
            summary.append(
                dict(
                    id=jobid,
                    attempt=d.name,
                    label=label(j),
                    result=r,
                    marker=digest(d / "complete.json"),
                )
            )
            update("CHECKED")
        state["next"] = None
        decision = base / "evaluation.json"
        if decision.is_file() and load(decision).get("cycle") == cycle:
            state["hypothesis"] = load(decision)["decision"]
        finish("BLOCKED" if state["blocked"] else "DONE")
        return 2 if state["blocked"] else 0


def research(root, store, operation, as_json):
    base = store(root)[0] / "research-v1"
    base.mkdir(parents=True, exist_ok=True)
    pause = base / "pause"
    status = base / "status.json"
    if operation == "pause":
        pause.touch()
    if operation in ("start", "weiter"):
        if operation == "weiter":
            pause.unlink(missing_ok=True)
        cfg = load(base / "config.json")
        require(cfg["schema"] == "halveth.garden.local.1", "Lokale Pfadbindung fehlt")
        code = process(base, queue(root, cfg))
    else:
        code = 0
    s = load(status) if status.exists() else {"phase": "READY"}
    s["pause_requested"] = pause.is_file()
    if operation == "status" and s.get("running"):
        with (base / "active.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                s["phase"] = "INTERRUPTED"
    if s.get("timeouts") and not as_json:
        print("Zeitlimit", ", ".join(s["timeouts"]))
    if as_json:
        print(json.dumps(s, ensure_ascii=False))
    else:
        print("Garden", s["phase"], "· Pause angefordert" if pause.exists() else "")
        print(
            "Geprüft",
            s.get("verified", 0),
            "von",
            s.get("total", 0),
            "· bereits vorhanden",
            s.get("reused", 0),
            "· Rest",
            s.get("remaining_s", "?"),
            "s",
        )
        print(
            "Zuletzt",
            s.get("last") or "–",
            "· aktiv",
            (s.get("running") or {}).get("label", "–"),
            "· danach",
            s.get("next") or "–",
        )
        print(
            "Hypothese",
            s.get("hypothesis", "–"),
            "· offene Beweise",
            s.get("unsat_unverified", 0),
            "· Blockaden",
            len(s.get("blocked", [])),
        )
        for item in s.get("blocked", [])[:3]:
            print(*item)
    return code

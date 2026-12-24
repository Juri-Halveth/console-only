#!/usr/bin/env bash
# Run with source in an existing HALVETH shell. No browser, file picker,
# Git prompts or automatic service starts. A reviewed local fast-forward
# of the research lab requires --labor-ff or --labor-aktuell.
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    echo 'Mit source in der HALVETH-Bash laden.' >&2
    exit 2
fi
_hvb_sources() {
    "$hv_python" -I -B -X utf8 - "$1" "$HOME" "$hv_bash" "$hv_station" <<'PY'
from pathlib import Path
import concurrent.futures, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, urllib.request, shlex

action, home, bash, station = sys.argv[1:]
home = Path(home).resolve(strict=True)
base = home / ".local/share/halveth"
prior = ".local/share/halveth/betrieb-20261224"
previous = (prior,prior+"-r2",prior+"-r3",prior+"-r4",prior+"-r5")
rel = prior+"-r6"
dest = home / rel
os.umask(0o077)
console = ("console-only", "13341207472ad14c7813e41f52324b6f26365015")
lab = ("halveth-forschungslabor", "6d1214d73ffee4abf21056075e0ea141045f038f")
public = {
    console: {"tools/halveth/"+n:n for n in (
        "album.py", "bridge.py", "check_station.py", "history_check.py", "runtime.bash",
        "runtime.py", "scene.py", "ready.py", "review_readback.py", "lab_update.py", "miner_file.py",
        "scene_benchmark.py", "BETRIEB.md")},
    lab: {"branches/fegefeuer-provenance-transducer/"+n:"fegefeuer/"+n for n in (
        "evidence.py","occurrences.py","fegefeuer_core.py")},
}
pins = {'BETRIEB.md': '1a93f9afaca932f6da264e5b6bf72462e080da71c2838f603a1724cc8511a722',
 'album.py': 'bfa4c0b378682770f3c6913117e9344ce87310b8c225647d6fb90eba7f24079e',
 'bridge.py': '3fef5d1114c19d1f46f0314911b237558ca1965853982c429ff639b1eb885493',
 'check_station.py': 'e9950ae8cf28202b5dd7964f2a6285b35ca5672576c6a01605f2ee648cc76550',
 'fegefeuer/evidence.py': 'bfb07869a8316269135086bbf084626615212ac84921257d089af0a4ade5b1ae',
 'fegefeuer/fegefeuer_core.py': 'bacd152c7e98b70901a241d3ef712d897ee4a3c84e2dcfbc2369aaf5b03b07eb',
 'fegefeuer/occurrences.py': '637c2938676441401aac35d4c1ee5fefdd0573dcfeeedf0b6fc2d09ba1fd986d',
 'history_check.py': 'b5114c33224619bb4b0a9914ba64918f459100f99d8ab05f1267065b79c5df78',
 'lab_update.py': '5e65ddf48f93ed01ea21061358f02528afc6038bc51ef75f6c22051c8d3dcb39',
 'miner_file.py': 'ba1a0091cb4663e72b3ad47c8f3cb885b60578e403623581eca1b803c9cc32c5',
 'ready.py': 'f5ea792faaa7c930a6d6551f1ed9fb966ce7401a9ab5ca97001cfa130ea36a9c',
 'review_readback.py': '461dd66bd18b595e80240dc1be005fe257f27b1b23dbdeec29ad5daaba90c01f',
 'runtime.bash': '3984cb7c63252b4825c9bc58f76cc563f1d3720ed97fca68d3a9a8b6b2f54f4e',
 'runtime.py': '8061a79fc612f07bd4e9b8359768cc063347b9a4125385994e73a34471224056',
 'scene.py': 'e94dafcc12b8690581c1f18aea7c20876d4c287dada893a17c1931cb88fe6873',
 'scene_benchmark.py': '74b3d55b2534a6105b89c60cc2d8b0b1d11a64371c210d3415544f4fc29f203b'}
private = ["station/"+name for name in (
    "audit.py","chain.py","channel.py","installed.py","publish_plan.py","release_0_1_2.py","AUDIT.md")]
private += ["studio/studio_node.py"]
private += ["dist/station-0.1.2/"+name for name in (
    "components.json","SHA256SUMS.txt","index.html","lucineta-quantus-windows-x64.exe")]

def require(ok, text):
    if not ok:
        raise ValueError(text)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def validate(path):
    require(not path.is_symlink() and not getattr(path,"is_junction",lambda:False)(), "Verknüpfung am Ziel")
    return path

def read_public(item):
    repo, commit, src, local = item
    url = f"https://raw.githubusercontent.com/Juri-Halveth/{repo}/{commit}/{src}"
    for attempt in range(2):
        try:
            with urllib.request.urlopen(url,timeout=18) as res:
                require(res.status == 200 and res.geturl()==url, "Unerwartete Antwort")
                data=res.read(512*1024)
            require(digest(data)==pins[local], "Geänderte öffentliche Quelle "+local)
            return local, data
        except OSError:
            if attempt:
                raise ValueError("Quelle nicht erreichbar "+local) from None

def git_source(repo, commit, paths):
    # Read a pinned commit in a fresh directory. Do not select or edit a user's worktree.
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0",GCM_INTERACTIVE="Never",
               GIT_ALLOW_PROTOCOL="https",GIT_NO_REPLACE_OBJECTS="1",GH_PROMPT_DISABLED="1")
    with tempfile.TemporaryDirectory() as tmp:
        def run(*cmd):
            return subprocess.run(cmd, env=env, cwd=tmp, stdin=subprocess.DEVNULL,
                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=60).stdout
        run("git","init","-q","--bare")
        remote="https://github.com/"+repo+".git"
        try:
            run("git","-c","credential.interactive=false","fetch","-q","--depth=1","--no-tags",remote,commit)
        except subprocess.CalledProcessError:
            if not shutil.which("gh"):
                raise
            # Ask for the exact revision, including older and non-default branches.
            revision = run("gh","api",f"repos/{repo}/commits/{commit}","--jq",".sha")
            require(revision.decode().strip()==commit,"Falsche API-Revision")
            result={}
            for path,target in paths.items():
                data=run("gh","api",f"repos/{repo}/contents/{path}?ref={commit}",
                         "-H","Accept: application/vnd.github.raw+json")
                require(0 < len(data) < 4*1024*1024,"Unerwartete API-Dateigröße")
                result[target]=data
            return result
        require(run("git","rev-parse","--verify",commit+"^{commit}").decode().strip()==commit,
                "Falsche Revision")
        result={}
        for path, target in paths.items():
            ref=commit+":"+path
            require(0 < int(run("git","cat-file","-s",ref)) < 4*1024*1024,"Unerwartete Dateigröße")
            result[target]=run("git","cat-file","blob",ref)
        return result

def store(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(data)

def settings():
    # Keep local paths out of distributed sources. Shell metacharacters in
    # any user-supplied path are quoted as data.
    config={k:os.environ[k] for k in (
        "HALVETH_PROJECTS","HALVETH_ALBUM_BRANCH","HALVETH_LAB_PATH","HALVETH_REVIEW_BRANCH","HALVETH_LOCAL_STATE",
        "HALVETH_HISTORY_ARCHIVE","HALVETH_HISTORY_TIP","HALVETH_STATION_RELEASE",
        "HALVETH_STATION_PATH","HALVETH_FEGEFEUER"
    ) if os.environ.get(k)}
    roots=list(home.glob("LUCINETA-Kandidat-*/Station-0.1.2/releases/node-1.0.10_cli-2.3.0"))
    if len(roots)==1 and roots[0].is_dir():
        config.setdefault("HALVETH_STATION_RELEASE",roots[0].as_posix())
    archives=list((home/"Downloads").glob("HALVETH-Nachhall-*.zip"))
    if len(archives)==1 and archives[0].is_file():
        config.setdefault("HALVETH_HISTORY_ARCHIVE",archives[0].as_posix())
    return "".join(f'if [[ -z ${{{key}-}} ]]; then {key}={shlex.quote(value)}; fi; export {key}\n'
                   for key,value in sorted(config.items())).encode()

def receipt(files, revision):
    return json.dumps({"revision":revision, "files":{k:digest(v) for k,v in files.items()}},
                      sort_keys=True, indent=2).encode()

def verify(root, name, keys, revision=None):
    data = json.loads(validate(root/name).read_bytes())
    require(set(data["files"])==set(keys),"Unvollständige Installation")
    if revision:
        require(data["revision"]==revision,"Andere Revision bereits installiert")
    for path, value in data["files"].items():
        require(digest(validate(root/path).read_bytes())==value,"Lokale Änderung "+path)
    return data["files"]

def fill(new, files):
    for name,data in files.items():
        if name.endswith(".py"):
            compile(data,name,"exec")
        store(new/name,data)

def station_files():
    require(re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+@[0-9a-f]{40}",station),
            "Station als GitHub-Eigentümer/Projekt@Revision angeben")
    try:
        print("Station · Git-Zugriff ohne Anmeldedialog.",flush=True)
        items=git_source(*station.split("@"),{k:k for k in private})
        require(set(items)==set(private),"Station unvollständig")
        items["station/release.json"]=receipt(items,station)
        return items
    except (OSError,ValueError,subprocess.SubprocessError):
        print("Station nicht erreichbar. Vorhandene Programme bleiben erhalten.",file=sys.stderr)
        return {}

def complete_station(items):
    # Publish the entry directory last. Accept pre-existing support files
    # only if identical, e.g. after interruption between the two renames.
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        new=Path(tmp)/"bundle"
        fill(new,items)
        for folder in ("studio","dist","station"):
            target=validate(dest/folder)
            if target.exists():
                require(folder!="station","Stationsordner belegt")
                current={p.relative_to(dest).as_posix() for p in target.rglob("*") if validate(p).is_file()}
                require(current=={p for p in items if p.startswith(folder+"/")} and
                        all((dest/p).read_bytes()==items[p] for p in current),"Abweichende lokale Dateien")
            else:
                (new/folder).rename(target)

def stage():
    base.mkdir(parents=True,exist_ok=True)
    validate(base)
    if validate(dest).exists():
        current=verify(dest,"release.json",[*pins,"local.bash"],console[1])
        require(all(current[k]==v for k,v in pins.items()),"Lokale Module weichen ab")
        if validate(dest/"station").exists():
            verify(dest,"station/release.json",private,station)
        elif station:
            items=station_files()
            if items:
                complete_station(items)
        print("Vorhandene HALVETH-Module geprüft.")
        return
    print("HALVETH · Konsole und Forschungslabor werden geprüft.",flush=True)
    requests=[(*source,k,v) for source,paths in public.items() for k,v in paths.items()]
    try:
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            files=dict(pool.map(read_public,requests))
    except ValueError:
        files={}
        for (repo,commit),paths in public.items():
            files.update(git_source("Juri-Halveth/"+repo,commit,paths))
    require({k:digest(v) for k,v in files.items()}==pins,"Quellen stimmen nicht überein")
    files["local.bash"]=settings()
    files["release.json"]=receipt(files,console[1])
    has_station=any((home/p/"station/audit.py").exists() for p in previous)
    if station:
        extra=station_files()
        require(extra or not has_station,
                "Station fehlt. Vorige Installation bleibt aktiv.")
        files.update(extra)
    elif has_station and not os.getenv("HALVETH_STATION_PATH"):
        raise ValueError("Für dieses Upgrade auch --station angeben. Vorige Installation bleibt aktiv.")
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        new=Path(tmp)/"bundle"
        fill(new,files)
        subprocess.run([bash,"--noprofile","--norc","-n",(new/"runtime.bash").as_posix()],check=True)
        new.rename(dest)

def activate_work():
    mark=validate(dest/"arbeit.aktiv")
    if not mark.exists():
        store(mark,b"pc pi\n")
    require(mark.is_file() and mark.read_bytes()==b"pc pi\n","Unbekannter Arbeitsmodus")

def startup(remove):
    rc=validate(home/".bashrc")
    exists=rc.is_file()
    before=rc.read_bytes() if exists else b""
    block=('\n# HALVETH Betrieb 20261224 BEGIN\n'
           'if declare -F halveth >/dev/null && [[ -f "$HOME/'+rel+'/runtime.bash" ]]; then\n'
           '    source "$HOME/'+rel+'/local.bash" &&\n'
           '    source "$HOME/'+rel+'/runtime.bash" || echo "HALVETH-Erweiterung nicht geladen" >&2\n'
           'fi\n# HALVETH Betrieb 20261224 END\n').encode()
    old=[block.replace(rel.encode(),p.encode()) for p in previous]
    count=before.count(block)+sum(before.count(item) for item in old)
    require(b"\x00" not in before and count<=1 and before.count(b"# HALVETH Betrieb 20261224 BEGIN")==count
            and before.count(b"# HALVETH Betrieb 20261224 END")==count and b"# HALVETH-Betrieb BEGIN" not in before,
            "Startdatei enthält einen anderen oder veränderten Block")
    if remove:
        if not count:
            return
        require(block in before,"Startdatei gehört zur Vorgängerversion")
        after=before.replace(block,b"",1)
    elif block in before:
        return
    else:
        after=next((before.replace(item,block,1) for item in old if item in before),before+block)
    backup=validate(base/"start-backups"/("bashrc-"+digest(before)+".bak"))
    if not backup.exists():
        store(backup,before)
    require(backup.read_bytes()==before,"Sicherung ungültig")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        new=Path(tmp)/"bashrc"
        store(new,after)
        if exists:
            os.chmod(new,stat.S_IMODE(rc.stat().st_mode))
        subprocess.run([bash,"--noprofile","--norc","-n",new.as_posix()],check=True)
        require(rc.exists()==exists and (not exists or rc.read_bytes()==before),"Parallele Änderung")
        os.replace(new,rc)
    print("Startdatei gesichert",backup)

try:
    if action=="stage":
        stage()
    elif action=="work":
        activate_work()
    elif action in ("install","remove"):
        if action=="install":
            for version in previous[-2:]:
                old=validate(home/version/"arbeit.aktiv")
                if not old.exists():
                    continue
                require(old.is_file() and old.read_bytes()==b"pc pi\n","Unbekannter bisheriger Arbeitsmodus")
                activate_work()
        startup(action=="remove")
    else:
        raise ValueError("Aktion unbekannt")
except (OSError,ValueError,KeyError,TypeError,SyntaxError,subprocess.SubprocessError) as e:
    sys.exit("HALVETH · "+str(e))
PY
}
_hvb_rc() {
    # Preserve a demonstrated difference if another independent check is open.
    if [[ $1 == 1 ]]; then rc=1; elif (( rc==0 )); then rc=2; fi
}
_hvb_start() {
    local hv_station= hv_python= hv_bash="$BASH" hv_item hv_save= hv_full= hv_interactive= hv_remove= rc=0
    local hv_prior="$HOME/.local/share/halveth/betrieb-20261224"
    local hv_dir="$hv_prior-r6" hv_console= hv_work= hv_review_album= hv_previous= hv_ready= hv_lab= hv_file=
    local -a hv_opts=()
    for hv_item in "$@"; do
        case "$hv_item" in
            --station=*) hv_station=${hv_item#*=} ;;
            --bereit) hv_ready=1 ;;
            --miner-datei) hv_file=1 ;;
            --review) hv_ready=1; hv_opts+=(--review) ;;
            --online) hv_ready=1; hv_opts+=(--online) ;;
            --labor-ff|--labor-aktuell)
                [[ -z $hv_lab ]] || { echo 'Nur einen Labor-Modus wählen.' >&2; return 2; }
                hv_lab=$hv_item ;;
            --sichern) hv_save=1 ;;
            --sichten) hv_review_album=1 ;;
            --arbeit) hv_work=1 ;;
            --pi-konsole) hv_console=1 ;;
            --full) hv_full=1 ;;
            --interactive) hv_interactive=1 ;;
            --remove) hv_remove=1 ;;
            *) echo 'Unbekannte Option' >&2; return 2 ;;
        esac
    done
    if [[ -n $hv_console && ( -z $hv_work || -n $hv_remove || -n $hv_interactive ) ]]; then
        echo '--pi-konsole braucht --arbeit und ist getrennt von --interactive und --remove.' >&2
        return 2
    fi
    for hv_item in py python3 python; do
        if type -P "$hv_item" >/dev/null && command "$hv_item" -IB -c 'import sys; sys.exit(sys.version_info<(3,11))' >/dev/null 2>&1; then
            hv_python=$hv_item
            break
        fi
    done
    [[ -n $hv_python ]] || { echo 'Python ab 3.11 fehlt.' >&2; return 2; }
    if type -P cygpath >/dev/null; then
        [[ -f $hv_bash.exe ]] && hv_bash="$hv_bash.exe"
        hv_bash=$(cygpath -am "$hv_bash") || return 2
    fi
    if [[ -n $hv_remove ]]; then
        _hvb_sources remove || return 2
        if [[ ${_halveth_audit_dir-} -ef "$hv_dir" && -n ${_halveth_audit_installed-} ]]; then
            halveth status --ohne-erweiterung || return 2
        fi
        return 0
    fi
    declare -F halveth >/dev/null || { echo 'Vorhandene HALVETH-Bash erforderlich.' >&2; return 2; }
    if [[ -n ${_halveth_audit_installed-} ]]; then
        if [[ $(declare -f halveth) != "$_halveth_audit_installed" ]]; then
            echo 'Router geändert. Keine Änderung.' >&2
            return 2
        fi
        if [[ ${_halveth_audit_dir-} -ef "$hv_prior" || ${_halveth_audit_dir-} -ef "$hv_prior-r2" || ${_halveth_audit_dir-} -ef "$hv_prior-r3" || ${_halveth_audit_dir-} -ef "$hv_prior-r4" || ${_halveth_audit_dir-} -ef "$hv_prior-r5" ]]; then
            hv_previous=$_halveth_audit_dir
        elif [[ ! ${_halveth_audit_dir-} -ef "$hv_dir" ]]; then
            echo 'Andere Erweiterung aktiv. Keine Änderung.' >&2
            return 2
        fi
    fi
    _hvb_sources stage || return 2
    local was_active=${_halveth_audit_installed-}
    if ! source "$hv_dir/local.bash" || ! source "$hv_dir/runtime.bash" ||
       ! _halveth_audit_check init || ! _hvb_sources install; then
        if [[ -z $was_active && -n ${_halveth_audit_installed-} ]]; then halveth status --ohne-erweiterung; fi
        if [[ -n $hv_previous ]]; then
            halveth status --ohne-erweiterung && source "$hv_previous/runtime.bash"
        fi
        return 2
    fi
    echo 'HALVETH aktiv. Ab hier folgen die ausgewählten Einzelprüfungen.'
    if [[ -n $hv_work ]]; then
        _hvb_sources work || return 2
        echo 'Arbeitsmodus aktiviert. Stoppe PC- und Pi-Miner über die vorhandene Steuerung.'
        if [[ -n $hv_console ]]; then
            halveth arbeit verbinden || _hvb_rc $?
        else
            halveth arbeit pause || _hvb_rc $?
        fi
    fi
    if [[ -n $hv_save ]]; then halveth vier-filme sichern || _hvb_rc $?; fi
    if [[ -n $hv_review_album ]]; then halveth vier-filme sichten || _hvb_rc $?; fi
    if [[ $hv_lab == --labor-aktuell ]]; then
        halveth labor aktualisieren || _hvb_rc $?
    elif [[ $hv_lab == --labor-ff ]]; then
        _halveth_audit_python "$hv_dir/lab_update.py" </dev/null || _hvb_rc $?
    fi
    if [[ -n $hv_ready ]]; then
        _halveth_audit_check status kurz || _hvb_rc $?
        halveth bereit "${hv_opts[@]}" || _hvb_rc $?
    else
        halveth status --bindings || _hvb_rc $?
    fi
    if [[ -n ${HALVETH_REVIEW_BRANCH-} ]]; then halveth status --historie || _hvb_rc $?; fi
    if [[ -n $hv_file ]]; then halveth quantus audit --miner-datei || _hvb_rc $?; fi
    if [[ -n $hv_full ]]; then
        if [[ -f "${HALVETH_STATION_PATH:-$hv_dir/station}/audit.py" ]]; then
            local -a scope=(--full)
            if [[ -n $hv_interactive ]]; then scope+=(--interactive); fi
            halveth quantus audit "${scope[@]}" || _hvb_rc $?
        else
            echo 'Quantus-Audit offen. Bestehende lokale Statusbefehle folgen.'
            halveth quantus station check || :
            halveth quantus geraet status pc || :
            (( rc )) || rc=2
        fi
    fi
    if (( rc==2 )); then echo 'Gesamtlauf · offene Punkte siehe Teilprüfungen.'; fi
    if (( rc==1 )); then echo 'Gesamtlauf · Abweichung festgestellt.'; fi
    return "$rc"
}
_hvb_done() { unset -f _hvb_rc _hvb_done _hvb_start _hvb_sources; return "$1"; }
if _hvb_start "$@"; then _hvb_done 0; else _hvb_done "$?"; fi

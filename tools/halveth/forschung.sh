#!/usr/bin/env bash
# Private paths are supplied by the existing Git Bash function. No startup hooks.
set -euo pipefail
base=${HALVETH_LOCAL_ROOT:?}
outputs=${HALVETH_OUTPUTS:?}
garden=${HALVETH_GARDEN_WSL:?}
help_forschung() {
    cat <<'HELP'
halveth forschung start|status|pause|weiter [--json]    SAT, gebundener Bestand
halveth forschung v5 start [--messung N]               V5, Standardmessung 0
halveth forschung v5 status [--json]                   V5, JSON
halveth forschung v5 pause|weiter                      V5, an Auftragsgrenze
halveth forschung 79 pruefen [--voll]                  gespeicherte Wege oder beide Suchläufe
halveth forschung pruefen [--voll]                     V5 + 79 + Rang 3. --voll mit Historie und neuer nativer Messung
halveth forschung rang3 version|status [--json]         Quellen, lokale Belege und offene Abschnitte
halveth forschung rang3 pruefen [--json]                Zeugen, GF(2), gespeicherte Protokolle
halveth forschung rang3 start [--messung N]             Garden. N=0 oder gebundene neue Messnummer
halveth forschung rang3 pause|weiter                    Nur diese Warteschlange
halveth forschung version                              Git-Stände und Interpreter
HELP
}
fail() { printf '%s\n' "$1" >&2; exit 2; }
linux_path() {
    local path
    path=$(cygpath -am -- "$1") || return
    [[ $path =~ ^([A-Za-z]):(/.*)$ ]] || fail "Kein lokales Laufwerk: $path"
    printf '/mnt/%s%s' "${BASH_REMATCH[1],,}" "${BASH_REMATCH[2]}"
}
export MSYS2_ARG_CONV_EXCL='*'
ubuntu=(wsl.exe -d Ubuntu --exec)
lock=(flock -n -E 75 "$garden/.zero/garden/research.lock")
r3() {
    local worker zip v5
    local -a guard=()
    if [[ $1 == start || $1 == weiter ]]; then guard=("${lock[@]}"); fi
    worker=$(linux_path "$base/lab/mathematikraum/sat/struktur/rang3/pruefstand.py") || return
    zip=$(linux_path "$base/evidence/HALVETH-RANG3-EXAKT.zip") || return
    v5=$(linux_path "$outputs/HALVETH-Funktionsrekonstruktion-V5.zip") || return
    "${ubuntu[@]}" "${guard[@]}" python3 -B "$worker" "$@" --garden "$garden" --archive "$zip" --v5 "$v5"
}
show_r3() {
    python -B -X utf8 -c '
import json,sys
r=json.load(sys.stdin)
g=r.get("garden",{})
b=r["binding"]
print("Rang 3 | V5 | 25 Starts | K bis 76 | Differenzrang 1 bis 3")
print("Archiv",b["archive"],"| Input",b["inputs"]["basis/input.json"])
print("Prüfer",r["source"]+"/pruefstand.py",r["sources"]["pruefstand.py"])
print("Kern",b["algorithm"],"|",b["verifier"])
if "fresh" in r:
    print("Jetzt geprüft:",r["fresh"]["witnesses"],"Pläne, 19.423 Elternkanten, ANF, Wahrheitstafeln und Protokolle. Keine neue native Suche.")
if g:
    print("Garden",g["phase"],"| geprüfte Abschnittsbelege",len(g.get("valid",[])),"von 5 | offen",g.get("missing","unbekannt"))
    print("Nativ",r["exclusion"],"| Modus",r["mode"],"| globales Minimum offen")
    if "new_sections" in r:
        print("Neu",r["new_sections"],"| wiederverwendet",g.get("last_cycle_reused"))
    if sys.argv[1]=="aggregate" and not g["full"]:
        sys.exit("Kein vollständiger Rang-3-Beleg. Mit halveth forschung rang3 status --json prüfen.")
' "$1"
}
case ${1:-hilfe} in
    hilfe|help|--help|-h) (( $# <= 1 )) || fail 'Zusätzliche Argumente'; help_forschung ;;
    version|--version)
        (( $# == 1 )) || fail 'Zusätzliche Argumente'
        for repo in lab console-only halveth-checkpoints; do
            printf '%s ' "$repo"; git -C "$base/$repo" log -1 --format='%H %D'
        done
        printf 'SAT Garden '; "${ubuntu[@]}" git -C "$garden" rev-parse HEAD
        printf 'SAT Labor '; "${ubuntu[@]}" git -C "$garden/../lab" rev-parse HEAD
        "${ubuntu[@]}" python3 --version
        r3 version | show_r3 version
        ;;
    rang3)
        shift
        (( $# > 0 )) || fail 'Aktion fehlt'
        case "$1" in
            version|status|pruefen)
                if (( $# == 2 )) && [[ $2 == --json ]]; then r3 "$1"
                elif (( $# == 1 )); then r3 "$1" | show_r3 "$1"
                else fail 'Nur --json zulässig'; fi ;;
            pause) (( $# == 1 )) || fail 'Zusätzliche Argumente'; r3 pause ;;
            start|weiter)
                if (( $# != 1 )); then
                    [[ $1 == start && $# == 3 && $2 == --messung && $3 =~ ^(0|[1-9][0-9]{0,17})$ ]] || fail 'Ungültige Messnummer'
                fi
                r3 "$@" ;;
            *) fail 'Unbekannte Rang-3-Aktion' ;;
        esac
        ;;
    status)
        if (( $# == 2 )) && [[ $2 == --json ]]; then
            sat=$("${ubuntu[@]}" /bin/bash "$garden/garden" forschung status --json)
            r3 status | python -B -X utf8 -c 'import json,sys; print(json.dumps(dict(json.loads(sys.argv[1]),rang3=json.load(sys.stdin)),sort_keys=True))' "$sat"
        elif (( $# == 1 )); then
            "${ubuntu[@]}" /bin/bash "$garden/garden" forschung status
            r3 status | show_r3 status
        else fail 'Nur --json zulässig'; fi
        ;;
    start|weiter|pause)
        if [[ $1 == pause ]]; then lock=(); fi
        exec "${ubuntu[@]}" "${lock[@]}" /bin/bash "$garden/garden" forschung "$@"
        ;;
    v5)
        shift
        action=${1-}
        case $action in
            start|weiter|pause|status) shift ;;
            *) fail 'V5 erwartet start, weiter, pause oder status' ;;
        esac
        args=()
        if [[ $action == start && $# == 2 && $1 == --messung && $2 =~ ^(0|[1-9][0-9]{0,8}|1000000000)$ ]]; then
            args=(-Messung "$2")
        elif [[ $action == status && $# == 1 && $1 == --json ]]; then
            :
        elif (( $# )); then
            fail 'Ungültige V5-Argumente'
        fi
        exec powershell.exe -NoProfile -NonInteractive -File "$(cygpath -aw "$outputs/V5-Garden.ps1")" -Aktion "$action" "${args[@]}"
        ;;
    79|pruefen)
        mode=$1; shift
        if [[ $mode == 79 ]]; then
            [[ ${1-} == pruefen ]] || fail '79 erwartet pruefen'
            shift
        fi
        args=()
        if (( $# )); then
            [[ $# == 1 && $1 == --voll ]] || fail 'Nur --voll zulässig'
            if [[ $mode == 79 ]]; then args=(--full); else args=(--voll); fi
        fi
        here=$(linux_path "$base/lab/mathematikraum/sat/struktur/nachtrag79")
        evidence=$(linux_path "$base/evidence/HALVETH-79-NACHTRAG.zip")
        input=$(linux_path "$outputs")
        script=pruefkette.py
        if [[ $mode == 79 ]]; then
            input+=/HALVETH-Funktionsrekonstruktion-V5.zip
            script=pruefen.py
        fi
        "${ubuntu[@]}" "${lock[@]}" python3 -B "$here/$script" "$input" "$evidence" "${args[@]}"
        if [[ $mode == pruefen ]]; then
            if (( ${#args[@]} )); then
                r3 start --messung "$(date +%s%3N)" | show_r3 aggregate
            else
                r3 pruefen | show_r3 aggregate
            fi
        fi
        ;;
    *) help_forschung >&2; exit 2 ;;
esac

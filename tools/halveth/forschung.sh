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
halveth forschung pruefen [--voll]                     V5 und 79, optional Historie mit Untergrenze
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
        ;;
    start|weiter|pause|status)
        if [[ $1 == pause || $1 == status ]]; then lock=(); fi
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
        exec "${ubuntu[@]}" "${lock[@]}" python3 -B "$here/$script" "$input" "$evidence" "${args[@]}"
        ;;
    *) help_forschung >&2; exit 2 ;;
esac

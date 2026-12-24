# Source after defining the existing Bash function. No startup network or Git access.
# Only the shell's own function declaration is redefined. No command output from
# other programs, file contents, arguments or download strings enter eval.
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    printf '%s\n' 'Bitte in der HALVETH-Bash mit source laden.' >&2
    exit 2
fi
if ! declare -F halveth >/dev/null; then
    printf '%s\n' 'HALVETH ist noch nicht geladen. Vorhandene Funktion zuerst laden.' >&2
    return 2
fi
if [[ $(declare -f halveth) == *'_halveth_audit_route "$@"'* ]]; then
    if [[ ${_halveth_audit_installed-} != "$(declare -f halveth)" || -z ${_halveth_audit_saved-} ]]; then
        printf '%s\n' 'Veränderte Bindung. Neue Sitzung zum Prüfen verwenden.' >&2
        return 2
    fi
    # Keep both the original text and the installed function. Its two hooks
    # are looked up dynamically. An upgrade need not reparse any heredocs.
else
    _halveth_audit_saved=$(declare -f halveth) || return 2
    unset _halveth_audit_installed
fi
_halveth_audit_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || return 2
[[ $_halveth_audit_saved == 'halveth ()'* && $_halveth_audit_saved == *'{'* ]] || return 2

_halveth_audit_python() {
    local launcher
    for launcher in py python3 python; do
        type -P "$launcher" >/dev/null || continue
        if command "$launcher" -I -B -c 'import sys; sys.exit(sys.version_info < (3,11))' >/dev/null 2>&1; then
            command "$launcher" -I -B -X utf8 "$@"
            return $?
        fi
    done
    printf '%s\n' 'Python ab 3.11 fehlt.' >&2
    return 2
}
_halveth_audit_check() {
    printf '%s\n' "$_halveth_audit_saved" | _halveth_audit_python "$_halveth_audit_dir/runtime.py" "$@"
}
# Re-evaluate only Bash's own function declaration. A literal CR in the
# pretty-printed log filter can be lost when reparsed under Git Bash.
_halveth_original() {
    local hv_code=$_halveth_audit_saved
    local hv_cr="log=\${log//'"$'\r'"'/};" hv_escaped="log=\${log//\$'\\r'/};"
    if [[ $hv_code == *"$hv_cr"* ]]; then
        hv_code=${hv_code/"$hv_cr"/"$hv_escaped"}
    fi
    builtin eval "$hv_code"
}

_halveth_pi_session() {
    # Use the controller's existing session. Only an explicit request may
    # open its native login window. Never relay input to that window.
    local hv_attempt
    if halveth quantus sitzung status </dev/null >/dev/null 2>&1; then
        echo 'Pi-Sitzung bereits offen.' >&2
        return 0
    fi
    echo 'Pi-Konsole wird einmal geöffnet. Falls nötig dort lokal anmelden.' >&2
    halveth quantus konsole || return 2
    for ((hv_attempt=0; hv_attempt<45; hv_attempt++)); do
        if halveth quantus sitzung status </dev/null >/dev/null 2>&1; then
            echo 'Pi-Sitzung verbunden.' >&2
            return 0
        fi
        sleep 2 || return 2
    done
    echo 'OFFEN Pi-Sitzung nicht bestätigt. Nach Anmeldung: halveth arbeit pause' >&2
    return 2
}

_halveth_miner_off() {
    local hv_line
    if ! hv_line=$(halveth quantus geraet status "$1" </dev/null); then
        printf 'OFFEN %s · Geräteabfrage fehlgeschlagen.\n' "$1" >&2
        return 2
    fi
    hv_line=${hv_line%$'\r'}
    printf '%s\n' "$hv_line" >&2
    # Whitelist the observed suffix only. Extra state fields must not pass.
    if [[ $hv_line != *$'\n'* && $hv_line != *$'\r'* &&
          $hv_line =~ ^(pc|pi)[[:blank:]]+\|[[:blank:]]+Node[[:blank:]]+[^|]+[|][[:blank:]]+Miner[[:blank:]]+Aus([[:blank:]]+·[[:blank:]]+Worker[[:blank:]]+pausiert)?[[:blank:]]*$ &&
          ${BASH_REMATCH[1]} == "$1" ]]; then
        return 0
    fi
    printf 'OFFEN %s · „Miner Aus“ nicht eindeutig bestätigt.\n' "$1" >&2
    return 2
}

_halveth_mining_pause() {
    local hv_device hv_failed=0 hv_mode=${1-pause}
    _halveth_audit_check arbeitscheck || return $?
    if [[ $hv_mode == verbinden ]]; then
        _halveth_pi_session || hv_failed=1
        # The controller may have changed during interactive login.
        _halveth_audit_check arbeitscheck || return $?
    fi
    for hv_device in pc pi; do
        if [[ $hv_mode != pruefen ]] && ! halveth quantus miner aus "$hv_device" </dev/null; then
            printf 'OFFEN %s · Miner-Stopp fehlgeschlagen.\n' "$hv_device" >&2
            if [[ $hv_device == pi && $hv_mode == pause ]]; then
                echo 'Bei fehlender Pi-Sitzung einmal: halveth arbeit verbinden' >&2
            fi
            hv_failed=1
            continue
        fi
        _halveth_miner_off "$hv_device" || hv_failed=1
    done
    if (( hv_failed )); then
        echo 'OFFEN Beide Miner müssen Aus melden. Keine Freigabe für Lastbefehle.' >&2
        return 2
    fi
    echo 'PC und Pi melden Miner Aus. Kein automatischer Neustart.' >&2
}

_halveth_load_job() {
    case ${1-} in
        pruefen) [[ $# == 1 ]] ;;
        studio) [[ $# == 2 && ( $2 == pruefen || $2 == --benchmark ) ]] ;;
        vier-filme) [[ $# -ge 2 && ( $2 == rendern || $2 == render || $2 == pruefen ) ]] ;;
        film) [[ ${2-} == lernkino && ${3-} == stein && ( ${4-} == rendern || ${4-} == pruefen ) ]] ;;
        forschung) [[ ${2-} == pruefen ]] ;;
        quantus) [[ ${2-} == rtx && ${3-} == analyse ]] ;;
        *) return 1 ;;
    esac
}

_halveth_ready() {
    local review= online= item primary=0 secondary=0 result
    for item in "$@"; do
        case "$item" in
            --review) review=1 ;;
            --online) online=--online ;;
            *) printf '%s\n' 'halveth bereit [--online] [--review]' >&2; return 2 ;;
        esac
    done
    printf '%s\n' "$_halveth_audit_saved" |
        _halveth_audit_python "$_halveth_audit_dir/ready.py" ${online:+"$online"} || primary=$?
    if [[ -n $review ]]; then
        if _halveth_audit_check review-check; then
            if result=$(_halveth_original && halveth ai review-status); then
                printf '%s\0%s\n' "$_halveth_audit_saved" "$result" |
                    _halveth_audit_python "$_halveth_audit_dir/review_readback.py" || secondary=$?
            else
                echo 'NOVA-Rücklesen offen. Details mit halveth ai review-status.'
                secondary=2
            fi
        else
            secondary=$?
        fi
    fi
    if (( primary==1 || secondary==1 )); then return 1; fi
    if (( primary || secondary )); then return 2; fi
    return 0
}
_halveth_audit_quantus() {
    local client
    if [[ ${1-} == --miner-datei ]]; then
        shift
        if (( $# == 0 )); then
            printf '%s\n' "$_halveth_audit_saved" |
                _halveth_audit_python "$_halveth_audit_dir/miner_file.py" --router
            return "${PIPESTATUS[1]}"
        fi
        _halveth_audit_python "$_halveth_audit_dir/miner_file.py" -- "$@" </dev/null
        return $?
    fi
    local -x HALVETH_GIT_SSH="${HALVETH_GIT_SSH-}"
    if [[ -z $HALVETH_GIT_SSH ]] && type -P cygpath >/dev/null && client=$(type -P ssh); then
        HALVETH_GIT_SSH=$(cygpath -am "$client") || return 2
    fi
    if [[ " $* " == *' --full '* && -z ${HALVETH_SKIP_RTX-} ]]; then
        # The existing local RTX query is read-only. Only a strictly selected
        # set of its fields reaches the separate observation section.
        (_halveth_original && halveth quantus rtx status) 2>/dev/null |
            _halveth_audit_python "$_halveth_audit_dir/check_station.py" "$@"
        return "${PIPESTATUS[1]}"
    fi
    _halveth_audit_python "$_halveth_audit_dir/check_station.py" "$@" </dev/null
}
_halveth_audit_intercepts() {
    if [[ -f $_halveth_audit_dir/arbeit.aktiv ]] && _halveth_load_job "$@"; then return 0; fi
    case ${1-} in
        status|pruefen|bereit|arbeit|ai|--help|-h|help|'') return 0 ;;
        labor) [[ ${2-} == aktualisieren ]] ;;
        quantus) [[ ${2-} == audit ]] ;;
        studio) [[ ${2-} == pruefen || ${2-} == --receipt-demo || ${2-} == --quelle || ${2-} == --benchmark ]] ;;
        vier-filme) [[ ${2-} == sichern || ${2-} == sichten ]] ;;
        *) return 1 ;;
    esac
}
_halveth_audit_route() {
    local first=0 second=0
    if [[ $(declare -f halveth) != "$_halveth_audit_installed" ]]; then
        printf '%s\n' 'HALVETH DIVERGED · Router nach dem Laden verändert.' >&2
        return 1
    fi
    if [[ -f $_halveth_audit_dir/arbeit.aktiv ]] && _halveth_load_job "$@"; then
        _halveth_mining_pause >&2 || return $?
        case $1 in
            pruefen|studio) ;;
            *) ( _halveth_original && halveth "$@" ); return $? ;;
        esac
    fi
    case ${1-} in
        arbeit)
            if [[ $# == 2 && ( $2 == pause || $2 == verbinden || $2 == pruefen ) ]]; then
                _halveth_mining_pause "$2"
            elif [[ $# == 2 && $2 == status ]]; then
                if [[ -f $_halveth_audit_dir/arbeit.aktiv ]]; then
                    echo 'Miner-Pause für hinterlegte Lastbefehle aktiviert. Gerätezustand ungeprüft.'
                else
                    echo 'Miner-Pause nur mit halveth arbeit. Gerätezustand ungeprüft.'
                fi
            elif [[ $# -ge 3 && $2 == -- ]]; then
                shift 2
                _halveth_mining_pause >&2 || return $?
                ( "$@" )
            else
                echo 'halveth arbeit pause | verbinden | pruefen | status | -- PROGRAMM [ARGUMENTE]' >&2
                return 2
            fi ;;
        status|pruefen)
            if [[ $# == 2 && $2 == --bindings ]]; then
                _halveth_audit_check "$1"; return $?
            elif [[ $# == 2 && $1 == status && $2 == --historie ]]; then
                _halveth_audit_check historie; return $?
            elif [[ $# == 2 && $1 == status && $2 == --ohne-erweiterung ]]; then
                _halveth_original || return 2
                unset _halveth_audit_installed _halveth_audit_saved
                return 0
            elif [[ $# == 1 ]]; then
                _halveth_audit_check "$1" || first=$?
            fi
            # The existing self-check inspects its own exact declaration.
            (_halveth_original && halveth "$@") || second=$?
            if (( first == 1 )); then return 1; fi
            if (( second )); then return "$second"; fi
            return "$first" ;;
        bereit) _halveth_ready "${@:2}" ;;
        labor)
            [[ $# == 2 && $2 == aktualisieren ]] || return 2
            _halveth_audit_python "$_halveth_audit_dir/lab_update.py" --latest </dev/null ;;
        quantus) _halveth_audit_quantus "${@:3}" ;;
        vier-filme) [[ $# == 2 ]] || return 2; _halveth_audit_check "$2" ;;
        studio)
            [[ $# == 2 ]] || return 2
            if [[ $2 == --receipt-demo ]]; then _halveth_audit_check szene; return $?; fi
            if [[ $2 == --benchmark ]]; then
                _halveth_audit_python "$_halveth_audit_dir/scene_benchmark.py"; return $?
            fi
            _halveth_audit_check studio || first=$?
            if [[ $2 == pruefen ]]; then
                (_halveth_original && halveth "$@") || return $?
            fi
            return "$first" ;;
        ai)
            _halveth_audit_check ai -- "${2-}" || first=$?
            if (( first == 1 )) && [[ ${2-} != review-status ]]; then return 1; fi
            (_halveth_original && halveth "$@") ;;
        *)
            (_halveth_original && halveth "$@") || return $?
            printf '%s\n' '  bereit [--online] [--review]' '  labor aktualisieren (nur Fast-Forward, schreibt lokales main)' \
                '  status --bindings | status --historie | pruefen --bindings' \
                '  quantus audit --web|--full [--interactive] [--json] | quantus audit --miner-datei [DATEI]' \
                '  arbeit pause | verbinden | pruefen | status | -- PROGRAMM [ARGUMENTE]' '  vier-filme sichern | vier-filme sichten | studio --quelle | studio --receipt-demo | studio --benchmark' ;;
    esac
}
# Reconstruct a missing CR only when this one change recovers the complete
# enrolled routing table. The verifier returns a status, never shell text.
_halveth_apply_wrapper() {
    local hv_code=$_halveth_audit_saved hv_new=
    local hv_empty="log=\${log//''/};" hv_cr="log=\${log//'"$'\r'"'/};"
    local hv_escaped="log=\${log//\$'\\r'/};"
    if [[ $hv_code == *"$hv_empty"* ]] && _halveth_audit_check v-recover; then
        hv_code=${hv_code/"$hv_empty"/"$hv_cr"}
        hv_new=1
    fi
    if [[ -n $hv_new || $hv_code == *"$hv_cr"* ]]; then
        # Check both the saved and installed text after Bash's own reparse.
        local hv_canonical=$hv_code hv_probe
        hv_code=${hv_code/"$hv_cr"/"$hv_escaped"}
        hv_probe=$(builtin eval "$hv_code" && declare -f halveth) || return 2
        if [[ $hv_probe != "$hv_canonical" ]]; then
            echo 'V · Deklaration nicht verlustfrei lesbar. Keine Umbindung.' >&2
            return 2
        fi
    elif [[ -n ${_halveth_audit_installed-} ]]; then
        return 0
    fi
    builtin eval 'halveth () {
    if _halveth_audit_intercepts "$@"; then
        _halveth_audit_route "$@"
        return $?
    fi
'"${hv_code#*\{}" || return 2
    _halveth_audit_installed=$(declare -f halveth) || return 2
    if [[ -n $hv_new ]]; then
        _halveth_audit_saved=$hv_canonical
        printf '%s\n' 'V · CR-Filter aus der Erstbeobachtung wiederhergestellt. Basis unverändert.' >&2
    fi
}
_halveth_apply_wrapper || return 2
unset -f _halveth_apply_wrapper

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
    [[ ${_halveth_audit_installed-} == "$(declare -f halveth)" ]] && return 0
    printf '%s\n' 'Veränderte Bindung. Neue Sitzung zum Prüfen verwenden.' >&2
    return 2
fi
_halveth_audit_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || return 2
_halveth_audit_saved=$(declare -f halveth) || return 2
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
_halveth_audit_quantus() {
    local client
    local -x HALVETH_GIT_SSH="${HALVETH_GIT_SSH-}"
    if [[ -z $HALVETH_GIT_SSH ]] && type -P cygpath >/dev/null && client=$(type -P ssh); then
        HALVETH_GIT_SSH=$(cygpath -am "$client") || return 2
    fi
    if [[ " $* " == *' --full '* && -z ${HALVETH_SKIP_RTX-} ]]; then
        # The existing local RTX query is read-only. Only a strictly selected
        # set of its fields reaches the separate observation section.
        (builtin eval "$_halveth_audit_saved" && halveth quantus rtx status) 2>/dev/null |
            _halveth_audit_python "$_halveth_audit_dir/check_station.py" "$@"
        return "${PIPESTATUS[1]}"
    fi
    _halveth_audit_python "$_halveth_audit_dir/check_station.py" "$@" </dev/null
}
_halveth_audit_intercepts() {
    case ${1-} in
        status|pruefen|ai|--help|-h|help|'') return 0 ;;
        quantus) [[ ${2-} == audit ]] ;;
        studio) [[ ${2-} == pruefen || ${2-} == --receipt-demo || ${2-} == --quelle || ${2-} == --benchmark ]] ;;
        vier-filme) [[ ${2-} == sichern ]] ;;
        *) return 1 ;;
    esac
}
_halveth_audit_route() {
    local first=0 second=0
    if [[ $(declare -f halveth) != "$_halveth_audit_installed" ]]; then
        printf '%s\n' 'HALVETH DIVERGED · Router nach dem Laden verändert.' >&2
        return 1
    fi
    case ${1-} in
        status|pruefen)
            if [[ $# == 2 && $2 == --bindings ]]; then
                _halveth_audit_check "$1"; return $?
            elif [[ $# == 2 && $1 == status && $2 == --historie ]]; then
                _halveth_audit_check historie; return $?
            elif [[ $# == 2 && $1 == status && $2 == --ohne-erweiterung ]]; then
                builtin eval "$_halveth_audit_saved" || return 2
                unset _halveth_audit_installed _halveth_audit_saved
                return 0
            elif [[ $# == 1 ]]; then
                _halveth_audit_check "$1" || first=$?
            fi
            # The existing self-check inspects its own exact declaration.
            (builtin eval "$_halveth_audit_saved" && halveth "$@") || second=$?
            if (( first == 1 )); then return 1; fi
            if (( second )); then return "$second"; fi
            return "$first" ;;
        quantus) _halveth_audit_quantus "${@:3}" ;;
        vier-filme) [[ $# == 2 ]] || return 2; _halveth_audit_check sichern ;;
        studio)
            [[ $# == 2 ]] || return 2
            if [[ $2 == --receipt-demo ]]; then _halveth_audit_check szene; return $?; fi
            if [[ $2 == --benchmark ]]; then
                _halveth_audit_python "$_halveth_audit_dir/scene_benchmark.py"; return $?
            fi
            _halveth_audit_check studio || first=$?
            if [[ $2 == pruefen ]]; then
                (builtin eval "$_halveth_audit_saved" && halveth "$@") || return $?
            fi
            return "$first" ;;
        ai)
            _halveth_audit_check ai -- "${2-}" || first=$?
            if (( first == 1 )) && [[ ${2-} != review-status ]]; then return 1; fi
            (builtin eval "$_halveth_audit_saved" && halveth "$@") ;;
        *)
            (builtin eval "$_halveth_audit_saved" && halveth "$@") || return $?
            printf '%s\n' '  status --bindings | status --historie | pruefen --bindings' \
                '  quantus audit --web|--full [--interactive] [--json]' \
                '  vier-filme sichern | studio --quelle | studio --receipt-demo | studio --benchmark' ;;
    esac
}
# Keep the original routes and their pin literals visible to declare -f.
# Bash quotes the function body itself. Input to the prefix is constant.
builtin eval 'halveth () {
    if _halveth_audit_intercepts "$@"; then
        _halveth_audit_route "$@"
        return $?
    fi
'"${_halveth_audit_saved#*\{}" || return 2
_halveth_audit_installed=$(declare -f halveth) || return 2

#!/usr/bin/env bash
# Existing HALVETH workflow: local Bash entry, no installation or model download.
set -euo pipefail
halveth_entry_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
halveth_python=()
if command -v py >/dev/null 2>&1 && py -3.12 -I -B -c 'import sys; assert sys.version_info >= (3,10)' >/dev/null 2>&1; then
  halveth_python=(py -3.12)
elif command -v python3 >/dev/null 2>&1 && python3 -I -B -c 'import sys; assert sys.version_info >= (3,10)' >/dev/null 2>&1; then
  halveth_python=(python3)
elif command -v python >/dev/null 2>&1 && python -I -B -c 'import sys; assert sys.version_info >= (3,10)' >/dev/null 2>&1; then
  halveth_python=(python)
else
  echo 'STOP: Python >=3.10 fehlt; auf diesem Rechner wurde Python 3.12/3.14 verwendet.' >&2
  exit 2
fi
halveth_runtime="$halveth_entry_dir/halveth_local.py"
halveth_bound_bash="$BASH"
if command -v cygpath >/dev/null 2>&1; then
  [[ -f "$halveth_bound_bash.exe" ]] && halveth_bound_bash="$halveth_bound_bash.exe"
  halveth_bound_bash=$(cygpath -am "$halveth_bound_bash")
  halveth_runtime=$(cygpath -am "$halveth_runtime")
fi
export HALVETH_LOCAL_BASH="$halveth_bound_bash"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
export MSYS2_ENV_CONV_EXCL="${MSYS2_ENV_CONV_EXCL:+$MSYS2_ENV_CONV_EXCL;}HALVETH_LOCAL_BASH;HALVETH_GARDEN_BASH_EXE"
exec "${halveth_python[@]}" -I -B -X utf8 "$halveth_runtime" "$@"

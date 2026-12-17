#!/usr/bin/env bash

_run_ubuntu_prepare() {
    local root_dir="$1"
    local venv_dir="$root_dir/.venv"
    local venv_python="$venv_dir/bin/python"
    local requirements_file="$root_dir/requirements_ubuntu.txt"
    local install_marker="$venv_dir/.requirements_ubuntu_installed"

    if [[ ! -x "$venv_python" ]]; then
        python3 -m venv "$venv_dir" || return $?
    fi

    if [[ ! -f "$install_marker" || "$requirements_file" -nt "$install_marker" ]]; then
        "$venv_python" -m pip install -r "$requirements_file" || return $?
        touch "$install_marker" || return $?
    fi
}

_run_ubuntu_activate() {
    local root_dir
    root_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || return $?
    _run_ubuntu_prepare "$root_dir" || return $?
    source "$root_dir/.venv/bin/activate" || return $?
    printf 'Activated virtual environment: %s\n' "$VIRTUAL_ENV"
}

if [[ "${BASH_SOURCE[0]}" != "$0" ]]; then
    if _run_ubuntu_activate; then
        unset -f _run_ubuntu_prepare _run_ubuntu_activate
        return 0
    else
        _run_ubuntu_status=$?
        unset -f _run_ubuntu_prepare _run_ubuntu_activate
        return "$_run_ubuntu_status"
    fi
fi

set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

wait_if_interactive() {
    if [[ -t 0 ]]; then
        read -r -p 'Press Enter to close this window...' _ || true
    fi
}

PAUSE_ON_EXIT=0
if [[ "${1:-}" == "--pause" ]]; then
    PAUSE_ON_EXIT=1
    shift
fi

if [[ $# -lt 1 ]]; then
    printf 'Usage: %s [--pause] <python-script> [args...]\n' "$0" >&2
    printf 'Example: %s path/to/script.py\n' "$0" >&2
    wait_if_interactive
    exit 2
fi

SCRIPT="$1"
shift

if [[ ! -f "$SCRIPT" ]]; then
    printf 'Python script not found: %s\n' "$SCRIPT" >&2
    wait_if_interactive
    exit 2
fi

VENV_DIR="$ROOT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python"
REQUIREMENTS_FILE="$ROOT_DIR/requirements_ubuntu.txt"
_run_ubuntu_prepare "$ROOT_DIR"
unset -f _run_ubuntu_prepare _run_ubuntu_activate

if "$VENV_PYTHON" "$SCRIPT" "$@"; then
    STATUS=0
else
    STATUS=$?
fi

if [[ "$PAUSE_ON_EXIT" -eq 1 ]]; then
    wait_if_interactive
fi

exit "$STATUS"

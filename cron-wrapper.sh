#!/bin/bash
# cron-wrapper.sh — run a script with environment loaded from an env file.
#
# Cron jobs start with an almost-empty environment. This wrapper loads your
# variables first, then runs the target with the right interpreter.
#
# Usage:
#   cron-wrapper.sh /path/to/script.py [args...]
#   cron-wrapper.sh /path/to/script.sh [args...]
#
# Env file location, first match wins:
#   1. $CRON_ENV_FILE
#   2. ./.env next to this wrapper
#   3. $HOME/.cron-env
#
# The env file is a plain KEY=value list (one per line, # comments allowed).
# Nothing about which keys you use is hardcoded here — the wrapper exports
# whatever the file defines.
set -u

WRAPPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

ENV_FILE="${CRON_ENV_FILE:-}"
if [[ -z "$ENV_FILE" ]]; then
    if [[ -f "$WRAPPER_DIR/.env" ]]; then
        ENV_FILE="$WRAPPER_DIR/.env"
    elif [[ -f "$HOME/.cron-env" ]]; then
        ENV_FILE="$HOME/.cron-env"
    fi
fi

if [[ -n "$ENV_FILE" && -f "$ENV_FILE" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +a
fi

if [[ $# -lt 1 ]]; then
    echo "usage: cron-wrapper.sh <script> [args...]" >&2
    exit 2
fi

SCRIPT="$1"
shift

if [[ "$SCRIPT" == *.py ]]; then
    exec python3 "$SCRIPT" "$@"
elif [[ "$SCRIPT" == *.sh ]]; then
    exec bash "$SCRIPT" "$@"
else
    SHEBANG="$(head -1 "$SCRIPT" 2>/dev/null || true)"
    if [[ "$SHEBANG" == *python* ]]; then
        exec python3 "$SCRIPT" "$@"
    else
        exec bash "$SCRIPT" "$@"
    fi
fi

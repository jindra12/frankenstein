#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
export ORACLE_API_KEY
ORACLE_API_KEY=$(< "$ROOT/.oracle/secrets/oracle-api-key")
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
# Apply only before starting the listener, never against a watched live config.
exec 9>"$ROOT/.oracle/llama-swap-startup.lock"
flock -n 9 || { echo 'Another router launcher owns startup.' >&2; exit 3; }
python3 "$ROOT/scripts/prepare-gpu-switch-startup.py"
mkdir -p "$ROOT/.oracle/logs"
(exec 9>&-; exec python3 "$ROOT/scripts/configure-chat-default.py") > "$ROOT/.oracle/logs/chat-default-startup.log" 2>&1 &
exec "$ROOT/.oracle/runtimes/llama-swap/280/llama-swap" \
    -config "$ROOT/.oracle/llama-swap.json" -listen "127.0.0.1:${ORACLE_GATEWAY_PORT:-10110}" -watch-config "$@"

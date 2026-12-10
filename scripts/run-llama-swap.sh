#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
export ORACLE_API_KEY
ORACLE_API_KEY=$(< "$ROOT/.oracle/secrets/oracle-api-key")
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
exec "$ROOT/.oracle/runtimes/llama-swap/280/llama-swap" \
    -config "$ROOT/.oracle/llama-swap.json" -listen "127.0.0.1:${ORACLE_GATEWAY_PORT:-10110}" -watch-config "$@"

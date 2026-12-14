#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
unset MAGNITUDE_ICN_PATH # Always use the official matching release engine.
python3 "$ROOT/oracle/control.py" guard --ram-bytes "${ORACLE_GPU_HOST_BUDGET_BYTES:-22000000000}"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
if [[ -n ${ORACLE_MAGNITUDE_PRELOAD_MODEL:-} ]]; then
    [[ $ORACLE_MAGNITUDE_PRELOAD_MODEL != local:qwen4-* ]] || { echo 'Qwen now belongs to Gufo; refusing a stale Magnitude preload.' >&2; exit 3; }
    umask 077
    "$ROOT/scripts/preload-magnitude.sh" "$ORACLE_MAGNITUDE_PRELOAD_MODEL" > "$ROOT/.oracle/logs/primary-gpu-preload.log" 2>&1 &
fi
exec "$HOME/.magnitude/bin/magnitude" serve

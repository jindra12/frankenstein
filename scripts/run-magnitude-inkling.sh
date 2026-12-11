#!/usr/bin/env bash
# Upstream isolated-profile mode, not a separate inference implementation.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export MAGNITUDE_ICN_PATH="$ROOT/.oracle/runtimes/magnitude-inference/0.3.25-oracle-rowbudget1/installation.json"
[[ -f $MAGNITUDE_ICN_PATH ]] || { echo 'Install magnitude-inference-patch first; refusing unpatched fallback.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --ram-bytes "${ORACLE_GPU_HOST_BUDGET_BYTES:-10737418240}"
shopt -s nullglob
nodes=(/dev/dri/renderD*)
available=0
for node in "${nodes[@]}"; do
    if [[ -r $node && -w $node ]]; then available=1; break; fi
done
[[ $available == 1 ]] || { echo 'GPU render access is missing; refusing CPU fallback.' >&2; exit 3; }
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
export MAGNITUDE_DEV_DATA_DIR="$ROOT/.oracle/magnitude-isolation/inkling"
export MAGNITUDE_DEV_PORT=10106
[[ -f $MAGNITUDE_DEV_DATA_DIR/config.json ]] || { echo 'Run the magnitude-profiles installation module first.' >&2; exit 3; }
if [[ -n ${ORACLE_MAGNITUDE_PRELOAD_MODEL:-} ]]; then
    umask 077
    "$ROOT/scripts/preload-magnitude.sh" "$ORACLE_MAGNITUDE_PRELOAD_MODEL" > "$ROOT/.oracle/logs/inkling-preload.log" 2>&1 &
fi
exec "$HOME/.magnitude/bin/magnitude" serve

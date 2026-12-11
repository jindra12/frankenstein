#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
unset MAGNITUDE_ICN_PATH # Always use the official matching release engine.
python3 "$ROOT/oracle/control.py" guard --ram-bytes "${ORACLE_GPU_HOST_BUDGET_BYTES:-22000000000}"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
if [[ -n ${ORACLE_MAGNITUDE_PRELOAD_MODEL:-} ]]; then
    python3 - "$ROOT" "$ORACLE_MAGNITUDE_PRELOAD_MODEL" <<'PYGUARD'
import json,pathlib,sys
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/qwen4.lock.json').read_text());registry=json.loads((root/'.oracle/registry/qwen4-runtime.json').read_text())
assert registry['id']==lock['id'], 'Qwen registry does not match the pinned checkpoint; register it first.'
assert sys.argv[2]==registry['runtime_model_id'], 'Refusing a stale Qwen preload ID.'
weights=next(a for a in lock['artifacts'] if a['role']=='weights');path=root/'.oracle/models'/lock['id']/weights['filename']
with path.open('rb') as stream:assert stream.read(4)==b'GGUF', 'Qwen weights have a damaged GGUF header; refusing startup.'
PYGUARD
    umask 077
    "$ROOT/scripts/preload-magnitude.sh" "$ORACLE_MAGNITUDE_PRELOAD_MODEL" > "$ROOT/.oracle/logs/primary-gpu-preload.log" 2>&1 &
fi
exec "$HOME/.magnitude/bin/magnitude" serve

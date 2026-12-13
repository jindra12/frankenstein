#!/usr/bin/env bash
# Deploy the ComfyUI media backend as an owner-level user service (loopback only).
# Idempotent: safe to re-run; never disturbs already-running instances beyond a
# controlled reload. Requires the torch-ROCM runtime and ComfyUI sources in place.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Enable owner linger with the core installer first.' >&2; exit 3; }

# Verify pinned prerequisites before touching any service state.
runtime="$ROOT/.oracle/runtimes/torch-2.12.0-rocm7.14.0"
[[ -x "$runtime/bin/python" ]] || { echo 'Missing torch-ROCM runtime; run the artifacts modules first.' >&2; exit 4; }
comfyui_dir=$(ls -d "$ROOT/.oracle/sources/ComfyUI-"* 2>/dev/null | head -1)
[[ -n "$comfyui_dir" && -f "$comfyui_dir/main.py" ]] || { echo 'Missing ComfyUI sources.' >&2; exit 4; }
[[ -x "$ROOT/scripts/run-comfyui.sh" ]] || { echo 'Missing run-comfyui.sh launcher.' >&2; exit 4; }

mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/oracle-comfyui.service"
# Install the versioned unit definition as the single source of truth.
install -m 0644 "$ROOT/config/systemd/oracle-comfyui.service" "$unit"

systemd-analyze --user verify "$unit"
systemctl --user daemon-reload

# Only start if not already active; never restart a healthy running instance.
if ! systemctl --user is-active --quiet oracle-comfyui.service; then
    systemctl --user enable --now oracle-comfyui.service
fi
systemctl --user enable oracle-comfyui.service >/dev/null 2>&1 || true

# Health check: the ComfyUI API must answer on loopback before declaring success.
for attempt in {1..60}; do
    if curl --fail --silent --max-time 5 http://127.0.0.1:8188/system_stats -o /dev/null; then
        echo 'oracle-comfyui.service is active and its API answers on loopback port 8188.'
        exit 0
    fi
    sleep 2
done
echo 'ComfyUI service did not become healthy in time; check: journalctl --user -u oracle-comfyui.service' >&2
exit 5
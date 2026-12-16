#!/usr/bin/env bash
# Deploy the ComfyUI power-control bridge as an owner-level user service (loopback :8091).
# Idempotent: installs the unit and starts only if not already active.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Enable owner linger with the core installer first.' >&2; exit 3; }

mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/oracle-comfy-control.service"
install -m 0644 "$ROOT/config/systemd/oracle-comfy-control.service" "$unit"

systemd-analyze --user verify "$unit"
systemctl --user daemon-reload

if ! systemctl --user is-active --quiet oracle-comfy-control.service; then
    systemctl --user enable --now oracle-comfy-control.service
fi

for _ in {1..30}; do
    if curl --fail --silent --max-time 3 http://127.0.0.1:8091/health -o /dev/null; then
        echo 'oracle-comfy-control.service is active on loopback port 8091.'
        exit 0
    fi
    sleep 1
done
echo 'ComfyUI control bridge did not become healthy; check: journalctl --user -u oracle-comfy-control.service' >&2
exit 5
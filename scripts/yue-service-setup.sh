#!/usr/bin/env bash
# Deploy the YuE2 music server as an owner-level user service (loopback only).
# Idempotent: installs the pinned unit, starts only if not already active.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Enable owner linger with the core installer first.' >&2; exit 3; }

[[ -x "$ROOT/scripts/run-yue-server.sh" ]] || { echo 'Missing run-yue-server.sh launcher.' >&2; exit 4; }
[[ -x "$ROOT/.oracle/builds/yue2cpp/build/yue-server" ]] || { echo 'Missing yue2.cpp build.' >&2; exit 4; }

mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/oracle-yue.service"
install -m 0644 "$ROOT/config/systemd/oracle-yue.service" "$unit"

systemd-analyze --user verify "$unit"
systemctl --user daemon-reload

if ! systemctl --user is-active --quiet oracle-yue.service; then
    systemctl --user enable --now oracle-yue.service
fi
systemctl --user enable oracle-yue.service >/dev/null 2>&1 || true

for attempt in {1..90}; do
    if curl --fail --silent --max-time 5 http://127.0.0.1:8087/health -o /dev/null; then
        echo 'oracle-yue.service is active and its API answers on loopback port 8087.'
        exit 0
    fi
    sleep 2
done
echo 'YuE2 service did not become healthy in time; check: journalctl --user -u oracle-yue.service' >&2
exit 5
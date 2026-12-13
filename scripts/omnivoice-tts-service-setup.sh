#!/usr/bin/env bash
# Deploy the OmniVoice TTS/dubbing server as an owner-level user service (loopback only).
# Idempotent: installs the pinned unit, starts only if not already active.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Enable owner linger with the core installer first.' >&2; exit 3; }

[[ -x "$ROOT/scripts/run-omnivoice-tts-server.sh" ]] || { echo 'Missing run-omnivoice-tts-server.sh launcher.' >&2; exit 4; }

mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/oracle-omnivoice-tts.service"
install -m 0644 "$ROOT/config/systemd/oracle-omnivoice-tts.service" "$unit"

systemd-analyze --user verify "$unit"
systemctl --user daemon-reload

if ! systemctl --user is-active --quiet oracle-omnivoice-tts.service; then
    systemctl --user enable --now oracle-omnivoice-tts.service
fi
systemctl --user enable oracle-omnivoice-tts.service >/dev/null 2>&1 || true

# Model load on CPU can take a few minutes before the API answers.
for attempt in {1..150}; do
    if curl --fail --silent --max-time 5 http://127.0.0.1:8086/health -o /dev/null; then
        echo 'oracle-omnivoice-tts.service is active and its API answers on loopback port 8086.'
        exit 0
    fi
    sleep 2
done
echo 'OmniVoice TTS service did not become healthy in time; check: journalctl --user -u oracle-omnivoice-tts.service' >&2
exit 5

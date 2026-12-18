#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the intended owner account.' >&2; exit 3; }
runuser -u "$SUDO_USER" -- python3 "$ROOT/scripts/configure-llama-swap.py"
runuser -u "$SUDO_USER" -- python3 "$ROOT/scripts/prepare-opencode.py"
"$ROOT/scripts/services-setup.sh"
"$ROOT/scripts/searxng-setup.sh" --no-webui
"$ROOT/scripts/webui-setup.sh"
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=443 --yes http://127.0.0.1:3000
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=443 --set-path=/.well-known/opencode --yes http://127.0.0.1:3000/static/opencode-well-known.json
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=8443 --yes http://127.0.0.1:4096
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=8444 --yes http://127.0.0.1:10110
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=8445 --yes http://127.0.0.1:8451
echo 'Core services enabled for boot; web chat and model readiness still require functional checks.'

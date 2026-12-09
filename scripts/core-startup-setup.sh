#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the intended owner account.' >&2; exit 3; }
"$ROOT/scripts/services-setup.sh"
"$ROOT/scripts/webui-setup.sh"
runuser -u "$SUDO_USER" -- "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=443 --yes http://127.0.0.1:3000
echo 'Core services enabled for boot; web chat and model readiness still require functional checks.'

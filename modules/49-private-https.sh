#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
"$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=443 --yes http://127.0.0.1:3000
"$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=443 --set-path=/.well-known/opencode --yes http://127.0.0.1:3000/static/opencode-well-known.json
"$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale" \
    --socket "$ROOT/.oracle/tailscale.sock" serve --bg --https=8444 --yes http://127.0.0.1:10110
curl --fail --silent --show-error --max-time 10 http://127.0.0.1:3000/health

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
mkdir -p "$ROOT/.oracle/secrets/tailscale-data"
exec "$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscaled" \
    --tun=userspace-networking --port=0 \
    --state="$ROOT/.oracle/secrets/tailscale.state" \
    --statedir="$ROOT/.oracle/secrets/tailscale-data" \
    --socket="$ROOT/.oracle/tailscale.sock" \
    --socks5-server=127.0.0.1:1055

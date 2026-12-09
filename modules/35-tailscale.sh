#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated Tailscale binary lock for this platform.' >&2; exit 3; }
archive="$ROOT/.oracle/downloads/tailscale-1.106.4-amd64.tgz"
mkdir -p "$ROOT/.oracle/downloads" "$ROOT/.oracle/runtimes"
python3 "$ROOT/oracle/control.py" guard --disk-bytes 500000000
if [[ ! -f $archive ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --connect-timeout 20 \
        --retry 3 https://pkgs.tailscale.com/stable/tailscale_1.106.4_amd64.tgz -o "$archive.part"
    printf 'b2ed0c7b6109669d690ceef57e9112a0fc24f45c5cafacdc2ae999a91d1050f1  %s\n' "$archive.part" | sha256sum --check
    mv "$archive.part" "$archive"
fi
printf 'b2ed0c7b6109669d690ceef57e9112a0fc24f45c5cafacdc2ae999a91d1050f1  %s\n' "$archive" | sha256sum --check
python3 - "$archive" "$ROOT/.oracle/runtimes" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as archive:archive.extractall(sys.argv[2],filter='data')
PY
binary="$ROOT/.oracle/runtimes/tailscale_1.106.4_amd64/tailscale"
[[ $("$binary" version | head -1) == 1.106.4 ]]
"$binary" version
echo 'Tailscale client verified; owner login and private HTTPS validation remain separate steps.'

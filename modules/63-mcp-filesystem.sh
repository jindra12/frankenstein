#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
bash "$ROOT/modules/58-node-mcp.sh"
export PATH="$ROOT/.oracle/runtimes/node/node-v24.24.0-linux-x64/bin:$PATH"
python3 "$ROOT/oracle/control.py" guard --disk-bytes 500000000 --ram-bytes 500000000
runtime="$ROOT/.oracle/runtimes/mcp-filesystem"
mkdir -p "$runtime" "$ROOT/.oracle/mcp-workspace"
cp "$ROOT/config/mcp/package.json" "$ROOT/config/mcp/package-lock.json" "$runtime/"
npm ci --prefix "$runtime" --cache "$ROOT/.oracle/cache/npm" --ignore-scripts --omit=dev --engine-strict
"$ROOT/.oracle/runtimes/hermes-1.0.0/bin/python" "$ROOT/scripts/validate-filesystem-mcp.py"
python3 "$ROOT/scripts/configure-hermes.py"

#!/usr/bin/env bash
# Oracle model-management MCP over stdio.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
VENV="$ROOT/.oracle/runtimes/model-mcp"
if [ ! -x "$VENV/bin/python" ]; then
    "$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv" venv "$VENV" >/dev/null
    "$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv" pip install --python "$VENV/bin/python" "mcp==1.23.0" >/dev/null
fi
exec "$VENV/bin/python" "$ROOT/scripts/model-mcp-server.py"

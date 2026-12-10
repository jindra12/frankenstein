#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export HOST=127.0.0.1 PORT=10130
exec "$ROOT/.oracle/runtimes/mcp-git/bin/mcp-server-git" --repository "$ROOT" --transport streamable-http

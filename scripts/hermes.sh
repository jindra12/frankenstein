#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export HERMES_HOME="$ROOT/.oracle/hermes"
export UV_CACHE_DIR="$ROOT/.oracle/cache/uv"
export PATH="$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu:$PATH"
exec "$ROOT/.oracle/runtimes/hermes-1.0.0/bin/hermes" "$@"

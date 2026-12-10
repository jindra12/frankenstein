#!/usr/bin/env bash
# Deep research specialist; on-demand CPU inference via maintained llama.cpp.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/mirothinker-heretic-q5/MiroThinker-1.7-mini-heretic.i1-Q5_K_M.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10121}" --metrics
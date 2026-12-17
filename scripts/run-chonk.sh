#!/usr/bin/env bash
# NemoChonk Nano 95B A7B Uncensored (AtomicChat Q4_K_M) — CPU inference.
# Requires llama.cpp PR #35028 build at ~/downloads/llama.cpp/build (NemoChonk arch).
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
LLAMA_DIR=${CHONK_LLAMA_DIR:-$HOME/downloads/llama.cpp}
exec "$LLAMA_DIR/build/bin/llama-server" \
    -m "$HOME/downloads/chonk-build/chonk-q4km-p1.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10123}" --metrics \
    -c 8192 -b 2048 --jinja -np 1 --no-mtp

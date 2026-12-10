#!/usr/bin/env bash
# Molmo3 4B geometry/grounding specialist; patched llama.cpp build, CPU.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/builds/llama-src/build/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/molmo3-4b/text-q8.gguf" \
    --mmproj "$ROOT/.oracle/specialists/molmo3-4b/mmproj-f16.gguf" \
    --no-mmproj-offload -ngl 0 \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10125}" --metrics
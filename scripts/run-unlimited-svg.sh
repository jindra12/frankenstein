#!/usr/bin/env bash
# Unlimited-SVG editable SVG specialist; patched llama.cpp build, CPU.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/builds/llama-svg/build/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/unlimited-svg/q8.gguf" \
    --mmproj "$ROOT/.oracle/specialists/unlimited-svg/mmproj-bf16.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10126}" --metrics
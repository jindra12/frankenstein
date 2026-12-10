#!/usr/bin/env bash
# General specialist (voidsip Gemma-4 QAT); on-demand CPU inference.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/gemma4-voidsip-qat-q4/Huihui-gemma-4-26B-A4B-abliterated-Q4_0.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10123}" --metrics
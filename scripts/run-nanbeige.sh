#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/control.py" guard --ram-bytes 16000000000
mkdir -p "$ROOT/.oracle/contexts/nanbeige"
exec "$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server" \
  --model "$ROOT/.oracle/models/nanbeige-heretic/Nanbeige4.1-3B-heretic.Q6_K.gguf" \
  --alias nanbeige --gpu-layers 0 --threads 16 --threads-batch 16 \
  --parallel 1 --ctx-size 262144 --load-mode mmap --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on \
  --host 127.0.0.1 --port "${ORACLE_PORT:-10104}" --slot-save-path "$ROOT/.oracle/contexts/nanbeige" --metrics

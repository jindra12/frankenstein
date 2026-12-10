#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/control.py" guard --ram-bytes 24000000000
runtime="$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server"
model_dir="$ROOT/.oracle/models/minicpm5-abliterated"
mkdir -p "$ROOT/.oracle/secrets" "$ROOT/.oracle/contexts/minicpm5"
python3 - "$ROOT/.oracle/secrets/minicpm5-api-key" <<'PY'
import os,secrets,sys
from pathlib import Path
os.umask(0o077)
p=Path(sys.argv[1])
if not p.exists():p.write_text(secrets.token_hex(32)+'\n')
assert p.stat().st_mode & 0o077 == 0
PY
auth_args=(--api-key-file "$ROOT/.oracle/secrets/minicpm5-api-key")
if [[ ${ORACLE_MANAGED_PROXY:-0} == 1 ]]; then auth_args=(); fi
exec "$runtime" \
    --model "$model_dir/MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf" \
    --spec-draft-model "$model_dir/MiniCPM5-15B-A2.5B-DSpark.gguf" \
    --spec-type draft-dspark --gpu-layers 0 --gpu-layers-draft 0 \
    --threads 16 --threads-batch 16 --parallel 1 --ctx-size 524288 \
    --load-mode mmap --cache-type-k q8_0 --cache-type-v q8_0 --flash-attn on \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10101}" \
    "${auth_args[@]}" \
    --slot-save-path "$ROOT/.oracle/contexts/minicpm5" --metrics

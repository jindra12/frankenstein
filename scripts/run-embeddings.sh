#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/control.py" guard --ram-bytes 3000000000
python3 - "$ROOT/.oracle/secrets/embeddings-api-key" <<'PY'
import os,secrets,sys
from pathlib import Path
os.umask(0o077)
p=Path(sys.argv[1]);p.parent.mkdir(parents=True,exist_ok=True)
if not p.exists():p.write_text(secrets.token_hex(32)+'\n')
assert p.stat().st_mode & 0o077 == 0
PY
auth_args=(--api-key-file "$ROOT/.oracle/secrets/embeddings-api-key")
if [[ ${ORACLE_MANAGED_PROXY:-0} == 1 ]]; then auth_args=(); fi
exec "$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server" \
    --model "$ROOT/.oracle/models/bge-m3-q8/bge-m3-Q8_0.gguf" \
    --alias oracle-embedding --embedding --pooling cls --gpu-layers 0 \
    --threads 4 --threads-batch 4 --ctx-size 2048 --batch-size 2048 --ubatch-size 2048 \
    --parallel 1 --host 127.0.0.1 --port "${ORACLE_PORT:-10103}" \
    "${auth_args[@]}"

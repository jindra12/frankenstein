#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(ulimit -l) == unlimited ]] || { echo 'NPU service requires LimitMEMLOCK=infinity.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --ram-bytes 28000000000
model_id=${ORACLE_NPU_MODEL_ID:-gpt-oss-heretic-npu}
case "$model_id" in gpt-oss-heretic-npu|gpt-oss-reference) ;; *) echo 'Unvalidated NPU model profile' >&2; exit 3 ;; esac
[[ -f "$ROOT/.oracle/registry/$model_id.json" ]]
exec flm serve --model-dir "$ROOT/.oracle/models/$model_id" \
    --family gpt-oss --xclbin-folder GPT-OSS-20B-NPU2 --backend flm \
    --ctx-len 32768 --host 127.0.0.1 --port "${ORACLE_PORT:-10102}" --cors 0 --tools on

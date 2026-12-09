#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(ulimit -l) == unlimited ]] || { echo 'NPU service requires LimitMEMLOCK=infinity.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --ram-bytes 20000000000
[[ -f "$ROOT/.oracle/registry/gpt-oss-heretic-npu.json" ]]
exec flm serve --model-dir "$ROOT/.oracle/models/gpt-oss-heretic-npu" \
    --family gpt-oss --xclbin-folder GPT-OSS-20B-NPU2 --backend flm \
    --ctx-len 32768 --host 127.0.0.1 --port 10102 --cors 0 --tools on

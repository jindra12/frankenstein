#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
model_id=$(python3 - "$ROOT/.oracle/registry/inkling-runtime.json" <<'PY'
import json,sys
print(json.load(open(sys.argv[1]))['runtime_model_id'])
PY
)
python3 "$ROOT/scripts/validate-endpoint.py" --base-url http://127.0.0.1:10100/inference/v1 \
    --model "$model_id" --output "$ROOT/.oracle/benchmarks/inkling-functional.json" --vision

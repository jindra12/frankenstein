#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/scripts/validate-endpoint.py" --base-url http://127.0.0.1:10102/v1 \
    --model gpt-oss-heretic-npu:local --reasoning-effort low \
    --output "$ROOT/.oracle/benchmarks/gpt-oss-functional.json"

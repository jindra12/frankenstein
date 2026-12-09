#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/scripts/validate-endpoint.py" --base-url http://127.0.0.1:10101/v1 \
    --model MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf \
    --key-file "$ROOT/.oracle/secrets/minicpm5-api-key" \
    --output "$ROOT/.oracle/benchmarks/minicpm5-functional.json"

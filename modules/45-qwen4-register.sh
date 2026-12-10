#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
id=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$ROOT/config/qwen4.lock.json")
[[ -f "$ROOT/.oracle/registry/$id.json" ]] || { echo 'Run qwen4-artifacts first.' >&2; exit 3; }
python3 "$ROOT/scripts/configure-qwen4.py"

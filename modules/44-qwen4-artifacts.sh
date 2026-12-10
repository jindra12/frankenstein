#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/qwen4.lock.json"
echo 'Qwen4 Private-AI-US core, approved n-gram table, projector and native DFlash2 artifact verified; inference remains a separate validation.'

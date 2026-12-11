#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/qwen4.lock.json"
echo 'Tenet Qwen Q5_K_M, Q8 MTP and F16 projector artifacts verified; inference remains a separate validation.'

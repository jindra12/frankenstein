#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/minicpm5.lock.json"
echo 'MiniCPM5 Q4 and DSpark artifacts verified; inference and draft acceptance not yet validated.'

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/qwen4.lock.json"
echo 'Pinned owner-selected Qwen artifacts verified; actual inference is a separate validation.'

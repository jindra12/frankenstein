#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/qwen4.lock.json"
echo 'Qwen4 exact core, n-gram table and projector verified; runtime assembly is not yet validated.'

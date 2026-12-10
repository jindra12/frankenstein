#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -f "$ROOT/.oracle/registry/qwen4-gsq-rco-iq3-xxs.json" ]] || { echo 'Run qwen4-artifacts first.' >&2; exit 3; }
python3 "$ROOT/scripts/configure-qwen4.py"

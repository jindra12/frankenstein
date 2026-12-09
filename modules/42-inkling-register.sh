#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -f "$ROOT/.oracle/registry/inkling-v3-1.json" ]] || { echo 'Run inkling-artifacts first.' >&2; exit 3; }
python3 "$ROOT/scripts/configure-inkling.py"

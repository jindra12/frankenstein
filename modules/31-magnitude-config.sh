#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
bash "$ROOT/modules/30-magnitude.sh"
python3 "$ROOT/scripts/magnitude-activate.py"
python3 "$ROOT/scripts/magnitude-configure.py"

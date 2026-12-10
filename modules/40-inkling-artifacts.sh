#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/inkling.lock.json"
echo 'Exact Inkling ShortThink V2.1 IQ3_S, DSpark, BF16 projector and native DFlash2 artifacts verified; actual inference requires validation.'

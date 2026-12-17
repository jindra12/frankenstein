#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/chonk.lock.json"
echo 'AtomicChat uncensored Chonk artifacts verified; inference validation is separate.'

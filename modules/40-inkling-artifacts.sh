#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/inkling-v3.1.lock.json"
echo 'Exact Inkling v3.1 artifacts verified; inference and contexts require separate validation.'

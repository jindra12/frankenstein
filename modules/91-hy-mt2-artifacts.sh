#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/hy-mt2.lock.json"
echo "Specialist artifacts verified in staging; runtime registration and actual inference remain separate steps."

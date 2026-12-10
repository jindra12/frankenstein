#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -f "$ROOT/config/inkling.lock.json" ]] || { echo 'Missing active Inkling lock.' >&2; exit 3; }
python3 "$ROOT/scripts/configure-inkling.py"

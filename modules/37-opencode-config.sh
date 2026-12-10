#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/scripts/prepare-opencode.py"
"$ROOT/scripts/opencode.sh" --version

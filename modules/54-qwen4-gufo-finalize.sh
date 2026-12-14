#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if python3 -c 'import json,sys; sys.exit(not json.load(open(sys.argv[1]))["runtime_target"].startswith("Gufo"))' "$ROOT/config/qwen4.lock.json"; then
  "$ROOT/scripts/qwen-gufo-finalize.sh"
fi

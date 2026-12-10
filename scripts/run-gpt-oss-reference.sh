#!/usr/bin/env bash
# Official stock model is an unlisted diagnostic control, not a replacement.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export ORACLE_NPU_MODEL_ID=gpt-oss-reference ORACLE_PORT=10112
exec "$ROOT/scripts/run-gpt-oss.sh"

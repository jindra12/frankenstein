#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/artifacts.py" "$ROOT/config/gpt-oss-npu.lock.json"
echo 'GPT-OSS Q4NX/MXFP4 artifacts verified; NPU inference remains a separate validation.'

#!/usr/bin/env bash
# Maintenance command only: never installed as an automatic watchdog.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python="$ROOT/.oracle/runtimes/webui-tools/bin/python"
[[ -x $python ]] || python=python3
# With no arguments this is the owner's shutdown/reset command for all models.
if [[ $# == 0 ]]; then set -- --reset-runtime; fi
exec "$python" "$ROOT/scripts/clear-queue.py" "$@"

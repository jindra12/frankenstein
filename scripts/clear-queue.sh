#!/usr/bin/env bash
# Maintenance command only: never installed as an automatic watchdog.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python="$ROOT/.oracle/runtimes/webui-tools/bin/python"
[[ -x $python ]] || python=python3
exec "$python" "$ROOT/scripts/clear-queue.py" "$@"

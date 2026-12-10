#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python="$ROOT/.oracle/runtimes/webui-tools/bin/python"
[[ -x $python ]] || { echo 'Install webui-tools first.' >&2; exit 3; }
"$python" "$ROOT/scripts/configure-webui-skills.py"

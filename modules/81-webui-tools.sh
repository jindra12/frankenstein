#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
uv="$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv"
[[ -x $uv ]] || { echo 'Install the pinned uv module first.' >&2; exit 3; }
export UV_CACHE_DIR="$ROOT/.oracle/cache/uv-webui-tools"
environment="$ROOT/.oracle/runtimes/webui-tools"
python3 "$ROOT/oracle/control.py" guard --ram-bytes 2000000000 --disk-bytes 2000000000
if [[ ! -x $environment/bin/python ]]; then "$uv" venv --python python3.14 "$environment"; fi
"$uv" pip sync --python "$environment/bin/python" --require-hashes "$ROOT/config/webui-tools.requirements.lock"
"$environment/bin/python" "$ROOT/scripts/configure-webui-tools.py"
"$environment/bin/mcpo" --help > "$ROOT/.oracle/mcpo-help.txt"
echo 'Pinned WebUI tools client/bridge installed; native defaults configured. Live tool execution requires the functional validation step.'

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
uv="$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv"
[[ -x $uv && -x $ROOT/.oracle/runtimes/webui-tools/bin/mcpo ]] || { echo 'Install uv and webui-tools first.' >&2; exit 3; }
export UV_CACHE_DIR="$ROOT/.oracle/cache/uv-webui-tools"
environment="$ROOT/.oracle/runtimes/mcp-git"
python3 "$ROOT/oracle/control.py" guard --ram-bytes 2000000000 --disk-bytes 1000000000
if [[ ! -x $environment/bin/python ]]; then "$uv" venv --python python3.14 "$environment"; fi
"$uv" pip sync --python "$environment/bin/python" --require-hashes "$ROOT/config/mcp-git.requirements.lock"
"$environment/bin/mcp-server-git" --help > "$ROOT/.oracle/mcp-git-help.txt"
"$ROOT/scripts/mcp-git-service-setup.sh"
"$ROOT/.oracle/runtimes/webui-tools/bin/python" "$ROOT/scripts/configure-webui-git.py"
"$ROOT/.oracle/runtimes/webui-tools/bin/python" "$ROOT/scripts/validate-git-mcp.py"

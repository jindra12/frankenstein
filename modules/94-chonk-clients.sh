#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
# Refuses default promotion unless the real inference suite has passed.
python3 "$ROOT/scripts/register-chonk.py" --clients
python3 "$ROOT/scripts/build-webui-tool.py"
"$ROOT/.oracle/runtimes/webui-tools/bin/python" "$ROOT/scripts/configure-webui-chat-media.py"

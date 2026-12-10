#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
[[ $available -ge 20507813 ]] || { echo 'Browser startup would approach the 20GB RAM reserve.' >&2; exit 3; }
export HOME="$ROOT/.oracle/browser-workspace"
export PLAYWRIGHT_BROWSERS_PATH="$ROOT/.oracle/cache/playwright"
export PATH="$ROOT/.oracle/runtimes/node/node-v24.24.0-linux-x64/bin:$PATH"
cd "$HOME"
exec node "$ROOT/.oracle/runtimes/mcp-browser/node_modules/@playwright/mcp/cli.js" \
    --host 127.0.0.1 --port 10131 --headless --sandbox --isolated \
    --shared-browser-context --block-service-workers --ignore-roots \
    --executable-path "$PLAYWRIGHT_BROWSERS_PATH/chromium-1255/chrome-linux64/chrome" \
    --output-dir "$HOME/artifacts" --caps vision,pdf --codegen none

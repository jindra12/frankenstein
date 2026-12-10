#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export PATH="$ROOT/.oracle/runtimes/node/node-v24.24.0-linux-x64/bin:$PATH"
[[ -x $ROOT/.oracle/runtimes/webui-tools/bin/python ]] || { echo 'Install webui-tools first.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --ram-bytes 1000000000 --disk-bytes 2000000000
runtime="$ROOT/.oracle/runtimes/mcp-browser"
mkdir -p "$runtime"
cp "$ROOT/config/mcp-browser/package.json" "$ROOT/config/mcp-browser/package-lock.json" "$runtime/"
npm ci --prefix "$runtime" --cache "$ROOT/.oracle/cache/npm" --ignore-scripts --omit=dev --engine-strict
export PLAYWRIGHT_BROWSERS_PATH="$ROOT/.oracle/cache/playwright"
node "$runtime/node_modules/playwright/cli.js" install chromium
"$ROOT/scripts/playwright-service-setup.sh"
"$ROOT/.oracle/runtimes/webui-tools/bin/python" "$ROOT/scripts/configure-webui-playwright.py"
"$ROOT/.oracle/runtimes/webui-tools/bin/python" "$ROOT/scripts/validate-playwright-mcp.py"

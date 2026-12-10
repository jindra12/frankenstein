#!/usr/bin/env bash
# Crawl4AI crawling CLI in an isolated uv environment.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
VENV="$ROOT/.oracle/runtimes/crawl4ai"
if [ ! -x "$VENV/bin/crawl4ai-cli" ]; then
    "$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv" venv "$VENV" >/dev/null
    "$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv" pip install --python "$VENV/bin/python" "crawl4ai==0.9.6" >/dev/null
    "$VENV/bin/crawl4ai-setup" >/dev/null
fi
"$VENV/bin/crawl4ai-cli" --version 2>/dev/null || "$VENV/bin/python" -c "import crawl4ai;print('crawl4ai',crawl4ai.__version__)"
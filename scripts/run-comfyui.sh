#!/usr/bin/env bash
# ComfyUI 0.48.0 on the validated torch-ROCM runtime; loopback only.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/runtimes/torch-2.12.0-rocm7.14.0/bin/python" \
    "$ROOT/.oracle/sources/ComfyUI-96489a738aa2b10cf8505d63348543d5d9e0595a/main.py" \
    --listen 127.0.0.1 --port "${ORACLE_PORT:-8188}" \
    --reserve-vram "${ORACLE_COMFY_RESERVE_VRAM:-20}" \
    --disable-smart-memory --cache-none --lowvram
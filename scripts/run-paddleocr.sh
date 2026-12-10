#!/usr/bin/env bash
# PaddleOCR-VL document/OCR specialist on CPU llama.cpp.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/runtimes/llama-cpu-1579b02545274244eb159d204218d8dfab37baf0/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/paddleocr-vl/PaddleOCR-VL-1.8-GGUF.gguf" \
    --mmproj "$ROOT/.oracle/specialists/paddleocr-vl/mmproj.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10124}" --metrics
#!/usr/bin/env bash
# F5-TTS zero-shot cloning TTS server, loopback only, pinned venv runtime + weights.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

[[ -x "$ROOT/.oracle/runtimes/f5tts/bin/python" ]] || { echo 'Missing F5-TTS runtime.' >&2; exit 4; }
[[ -d "$ROOT/.oracle/webui-data/cache/huggingface/hub/models--SWivid--F5-TTS" ]] || { echo 'Missing F5-TTS weights (pre-warm once online).' >&2; exit 4; }

export HF_HOME="${ORACLE_F5_HF_HOME:-$ROOT/.oracle/webui-data/cache/huggingface}"
exec "$ROOT/.oracle/runtimes/f5tts/bin/python" "$ROOT/scripts/f5tts-tts-server.py"
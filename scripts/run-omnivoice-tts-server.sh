#!/usr/bin/env bash
# OmniVoice TTS/dubbing server, loopback only, pinned venv runtime + weights.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

[[ -x "$ROOT/.oracle/runtimes/omnivoice/bin/python" ]] || { echo 'Missing OmniVoice runtime.' >&2; exit 4; }
[[ -d "$ROOT/.oracle/webui-data/cache/huggingface/hub/models--k2-fsa--OmniVoice" ]] || { echo 'Missing OmniVoice weights.' >&2; exit 4; }

export HF_HOME="${ORACLE_TTS_HF_HOME:-$ROOT/.oracle/webui-data/cache/huggingface}"
export HF_HUB_OFFLINE=1
exec "$ROOT/.oracle/runtimes/omnivoice/bin/python" "$ROOT/scripts/omnivoice-tts-server.py"

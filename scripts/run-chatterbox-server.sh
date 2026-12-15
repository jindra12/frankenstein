#!/usr/bin/env bash
# Resemble AI Chatterbox zero-shot cloning TTS server, loopback only, pinned venv.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

[[ -x "$ROOT/.oracle/runtimes/chatterbox/bin/python" ]] || { echo 'Missing Chatterbox runtime.' >&2; exit 4; }

exec "$ROOT/.oracle/runtimes/chatterbox/bin/python" "$ROOT/scripts/chatterbox-tts-server.py"
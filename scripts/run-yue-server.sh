#!/usr/bin/env bash
# YuE2 music generation server (yue2.cpp), loopback only, pinned build + weights.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BUILD="$ROOT/.oracle/builds/yue2cpp/build"
MODEL="$ROOT/.oracle/specialists/yue2/models/YuE2-3B-Q5_K_M.gguf"
VAE="$ROOT/.oracle/specialists/yue2/models/YuE2-Vae-F32.gguf"
TRANSCRIBER="$ROOT/.oracle/specialists/yue2/models/SheetSage2-F32.gguf"
TOKENIZER="$ROOT/.oracle/specialists/yue2/models/yue2-mothersuperior-realaudio-tokenizer-v4-F32.gguf"
PORT="${ORACLE_YUE_PORT:-8087}"

[[ -x "$BUILD/yue-server" ]] || { echo 'Missing yue2.cpp build; run the specialists module first.' >&2; exit 4; }
[[ -f "$MODEL" && -f "$VAE" ]] || { echo 'Missing YuE2 weights.' >&2; exit 4; }

# Audio-input path: /transcribe (SheetSage2 + MERT beside it) and /tokenize.
EXTRA=()
if [[ -f "$TRANSCRIBER" && -f "$ROOT/.oracle/specialists/yue2/models/MERT-v2-FullSong-F32.gguf" ]]; then
  EXTRA+=(--transcriber "$TRANSCRIBER")
fi
if [[ -f "$TOKENIZER" && -f "$ROOT/.oracle/specialists/yue2/models/MERT-v2-FullSong-F32.gguf" ]]; then
  EXTRA+=(--tokenizer "$TOKENIZER")
fi

exec "$BUILD/yue-server" --model "$MODEL" --vae "$VAE" "${EXTRA[@]}" --host 127.0.0.1 --port "$PORT"
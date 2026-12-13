#!/usr/bin/env bash
# YuE2 music generation server (yue2.cpp), loopback only, pinned build + weights.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BUILD="$ROOT/.oracle/builds/yue2cpp/build"
MODEL="$ROOT/.oracle/specialists/yue2/models/YuE2-3B-Q5_K_M.gguf"
VAE="$ROOT/.oracle/specialists/yue2/models/YuE2-Vae-F32.gguf"
PORT="${ORACLE_YUE_PORT:-8087}"

[[ -x "$BUILD/yue-server" ]] || { echo 'Missing yue2.cpp build; run the specialists module first.' >&2; exit 4; }
[[ -f "$MODEL" && -f "$VAE" ]] || { echo 'Missing YuE2 weights.' >&2; exit 4; }

exec "$BUILD/yue-server" --model "$MODEL" --vae "$VAE" --host 127.0.0.1 --port "$PORT"
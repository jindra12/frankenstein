#!/usr/bin/env bash
# FLUX3 image generation as a router model via stable-diffusion.cpp server.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/runtimes/sdcpp/1f843098c1f25f432846aa7e4fc11011b53ff51c/sd-server" \
    -m "$ROOT/.oracle/models/flux3-klein-q8/FLUX-3-Image-Klein-Q8_0.gguf" \
    --llm "$ROOT/.oracle/models/flux3-klein-q8/Qwen3-VL-4B-Instruct-Uncensored-AD-Q6_K.gguf" \
    --vae "$ROOT/.oracle/models/flux3-klein-q8/ae.safetensors" \
    --listen-ip 127.0.0.1 --listen-port "${ORACLE_PORT:-10128}"
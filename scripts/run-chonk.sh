#!/usr/bin/env bash
# Exact AtomicChat uncensored Q4_K_M shards, unchanged; pinned Vulkan GPU build.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
gpu_device=$("$ROOT/.oracle/runtimes/chonk/bin/llama-server" --list-devices 2>&1 |
    awk '/Vulkan[0-9]+: AMD Radeon/ {sub(/:/,"",$1); print $1; exit}')
[[ $gpu_device =~ ^Vulkan[0-9]+$ ]] || { echo 'No AMD Radeon Vulkan device; refusing CPU fallback.' >&2; exit 3; }
exec "$ROOT/.oracle/runtimes/chonk/bin/llama-server" \
    -m "$ROOT/.oracle/specialists/chonk-atomic-uncensored-q4-k-m/NemoChonk-Nano-95B-A7B-Preview-Uncensored-Q4_K_M-00001-of-00002.gguf" \
    --host 127.0.0.1 --port "${ORACLE_PORT:-10132}" --metrics \
    --alias chonk --device "$gpu_device" -ngl 99 -c 1572864 -b 512 -ub 128 -t 16 -tb 16 \
    --jinja --chat-template-file "$ROOT/config/chonk-chat.jinja" \
    --reasoning-format deepseek -ctk q8_0 -ctv q8_0 -fa on -np 3

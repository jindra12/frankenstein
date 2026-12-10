#!/usr/bin/env bash
# TRELLIS.2 image-to-3D specialist; Lux3D runtime on Vulkan.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/.oracle/builds/lux3d/target/release/lux3d-cli" run trellis2 \
    --device vulkan --model-path "$ROOT/.oracle/specialists/trellis2/q8.gguf" \
    --source "${1:?input image}" --output "${2:?output .obj/.glb}" \
    --pipeline-type 512 --steps 12 --texture false
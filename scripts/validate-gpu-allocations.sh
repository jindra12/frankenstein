#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -x /opt/rocm/core-7.14/bin/hipcc ]] || { echo 'Install the pinned ROCm module first.' >&2; exit 3; }
mkdir -p "$ROOT/.oracle/benchmarks"
/opt/rocm/core-7.14/bin/hipcc --offload-arch=gfx1151 -O3 \
    -Wl,-rpath,/opt/rocm/core-7.14/lib "$ROOT/tests/hip-allocation.cpp" \
    -o "$ROOT/.oracle/hip-allocation"
python3 "$ROOT/scripts/memory-report.py"
python3 "$ROOT/scripts/benchmark-gpu-allocations.py"

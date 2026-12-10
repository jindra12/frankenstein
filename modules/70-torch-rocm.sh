#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -m) == x86_64 ]] || { echo 'No validated PyTorch wheel lock for this architecture.' >&2; exit 3; }
python3 - <<'PY'
from pathlib import Path
devices=[]
for path in Path('/sys/class/drm').glob('card[0-9]*/device'):
    try:devices.append((path/'vendor').read_text().strip()+':'+(path/'device').read_text().strip())
    except OSError:pass
assert '0x1002:0x1586' in devices,'This locked PyTorch device bundle targets gfx1151 Strix Halo; no validated bundle for the detected GPU'
PY
python3 "$ROOT/oracle/control.py" guard --disk-bytes 20000000000 --ram-bytes 4000000000
export UV_CACHE_DIR="$ROOT/.oracle/cache/uv"
uv="$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv"
runtime="$ROOT/.oracle/runtimes/torch-2.12.0-rocm7.14.0"
"$uv" venv --python /usr/bin/python3.14 --no-managed-python --allow-existing "$runtime"
"$uv" pip sync --python "$runtime/bin/python" --require-hashes --index https://repo.amd.com/rocm/whl-multi-arch/ "$ROOT/config/torch-rocm.requirements.txt"
export TORCH_BLAS_PREFER_HIPBLASLT=1
if [[ -r /dev/kfd ]]; then
    "$runtime/bin/python" "$ROOT/scripts/validate-torch-rocm.py"
else
    # New group membership is not inherited by an old login shell.
    printf -v validation '%q %q' "$runtime/bin/python" "$ROOT/scripts/validate-torch-rocm.py"
    sg render -c "$validation"
fi

#!/usr/bin/env bash
# Official Gufo container; no host ROCm replacement or locally patched kernels.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if ! python3 -c 'import json,sys; sys.exit(not json.load(open(sys.argv[1]))["runtime_target"].startswith("Gufo"))' "$ROOT/config/qwen4.lock.json"; then
  echo 'Gufo Qwen disabled by owner; skipping container installation.'
  exit 0
fi
[[ $(uname -m) == x86_64 && -e /dev/kfd ]] || { echo 'Gufo requires AMD GPU access on x86_64 Linux.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --disk-bytes 20000000000
image=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["image"])' "$ROOT/config/gufo.lock.json")
docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
docker run --rm --entrypoint gufo "$image" --version

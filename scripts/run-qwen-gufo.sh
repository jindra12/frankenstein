#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
mapfile -t pin < <(python3 - "$ROOT" <<'PY'
import json, pathlib, sys
r=pathlib.Path(sys.argv[1]); lock=json.loads((r/'config/qwen4.lock.json').read_text())
print(json.loads((r/'config/gufo.lock.json').read_text())['image'])
print(lock['id'])
for role in ['weights','vision_projector','dflash2']:
 print(next(a['filename'] for a in lock['artifacts'] if a['role']==role))
PY
)
mkdir -p "$ROOT/.oracle/cache/gufo-qwen"
# Docker and the already-enabled router can start concurrently at boot.
for attempt in {1..120}; do
  if docker info >/dev/null 2>&1; then break; fi
  [[ $attempt != 120 ]] || { echo 'Docker did not become ready at boot.' >&2; exit 3; }
  sleep 1
done
# Foreground container is owned by llama-swap; SIGTERM is forwarded by Docker.
# No public listener, host libraries, model conversion or NPU access.
exec docker run --rm --name oracle-qwen-gufo --network host \
  --user "$(id -u):$(id -g)" --group-add "$(stat -c %g /dev/kfd)" \
  --device /dev/kfd --device /dev/dri --ulimit memlock=-1:-1 \
  --cap-drop ALL --security-opt no-new-privileges \
  -e HOME=/tmp -e XDG_CACHE_HOME=/cache \
  -v "$ROOT/.oracle/specialists/${pin[1]}:/models:ro" \
  -v "$ROOT/.oracle/cache/gufo-qwen:/cache" \
  --entrypoint gufo "${pin[0]}" serve --host 127.0.0.1 --port "${ORACLE_PORT:-10107}" llm \
  --model "/models/${pin[2]}" --served-model-name qwen4 \
  --mmproj "/models/${pin[3]}" --speculative dflash2 --dflash-model "/models/${pin[4]}" \
  --min-p 0.01 --presence-penalty 1.5 \
  --context "${ORACLE_QWEN_CONTEXT:-524288}" --sessions "${ORACLE_QWEN_SESSIONS:-3}" \
  --cache-ram-reserve-bytes 20000000000 --cache-disk /cache/contexts \
  --cache-disk-bytes 68719476736

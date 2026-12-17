#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
# Registration validates the config before an atomic replacement. Other routes
# are preserved, apart from the owner-approved Qwen/Chonk mutually exclusive GPU group.
python3 "$ROOT/scripts/register-chonk.py"
curl --fail --silent --show-error --max-time 180 \
  http://127.0.0.1:10110/v1/chat/completions -H 'Content-Type: application/json' \
  --data '{"model":"chonk","messages":[{"role":"user","content":"Say hello."}],"max_tokens":256}' \
  -o "$ROOT/.oracle/chonk-install-warmup.json"
python3 "$ROOT/scripts/validate-chonk.py"

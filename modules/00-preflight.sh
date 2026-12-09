#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux ]] || { echo 'Linux required.' >&2; exit 3; }
for tool in python3 curl tar flock sha256sum; do
    command -v "$tool" >/dev/null || { echo "Missing bootstrap dependency: $tool" >&2; exit 3; }
done
python3 -c 'import sys; assert sys.version_info >= (3, 11)'
python3 "$ROOT/oracle/control.py" preflight

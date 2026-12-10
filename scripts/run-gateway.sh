#!/usr/bin/env bash
# Compatibility launcher: the gateway implementation is upstream llama-swap.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
exec "$ROOT/scripts/run-llama-swap.sh"

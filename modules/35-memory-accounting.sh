#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
sudo -n "$ROOT/scripts/memory-accounting-setup.sh"

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
export XDG_DATA_HOME="$ROOT/.oracle/opencode/data"
export XDG_CONFIG_HOME="$ROOT/.oracle/opencode/config"
export XDG_CACHE_HOME="$ROOT/.oracle/opencode/cache"
export OPENCODE_PASSWORD
OPENCODE_PASSWORD=$(< "$ROOT/.oracle/secrets/opencode-password")
exec "$ROOT/.oracle/runtimes/opencode/2.5.1/opencode" "$@"

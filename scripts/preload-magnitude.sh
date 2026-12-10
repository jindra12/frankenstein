#!/usr/bin/env bash
# One startup action using the official CLI, not an inference service.
set -Eeuo pipefail
model=${1:?Native model ID required}
owner_pid=$PPID
cli="$HOME/.magnitude/bin/magnitude"
for attempt in {1..120}; do
    kill -0 "$owner_pid" 2>/dev/null || exit 1
    if "$cli" models context "$model" "${ORACLE_MAGNITUDE_CONTEXT:-512k}" --json &&
       "$cli" models load "$model" --json; then exit 0; fi
    sleep 2
done
echo 'Magnitude startup preload failed; inspect the native runtime log.' >&2
exit 1

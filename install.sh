#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export ORACLE_ROOT="$ROOT" ORACLE_STATE="$ROOT/.oracle"
umask 077
mkdir -p "$ORACLE_STATE/logs" "$ORACLE_STATE/checkpoints"
exec 9>"$ORACLE_STATE/install.lock"
flock -n 9 || { echo 'Another installation is running.' >&2; exit 1; }
if [[ ${1:-} == --resume ]]; then shift; fi
action=${1:-all}
[[ $# -le 1 ]] || { echo 'Usage: ./install.sh [--resume] [all|list|status|COMPONENT]' >&2; exit 2; }
mapfile -t modules < <(find "$ROOT/modules" -maxdepth 1 -name '[0-9][0-9]-*.sh' -printf '%f\n' | sort)
if [[ $action == list ]]; then
    printf '%s\n' "${modules[@]}"
    echo 'Additional requested components: config/components.json'
    exit 0
fi
if [[ $action == status ]]; then
    python3 "$ROOT/oracle/control.py" status
    exit 0
fi
found=0
for module in "${modules[@]}"; do
    name=${module#*-}; name=${name%.sh}
    [[ $action == all || $action == "$name" ]] || continue
    found=1
    log="$ORACLE_STATE/logs/$(date -u +%Y%m%dT%H%M%S)-$name.log"
    printf 'Running %s; log: %s\n' "$name" "$log"
    rm -f -- "$ORACLE_STATE/checkpoints/$name.json"
    if bash "$ROOT/modules/$module" 2>&1 | tee "$log"; then
        python3 "$ROOT/oracle/control.py" checkpoint "$name" "$module"
    else
        code=${PIPESTATUS[0]}
        printf '%s failed (exit %s); no success checkpoint written.\n' "$name" "$code" >&2
        exit "$code"
    fi
done
[[ $found == 1 ]] || { echo "Unknown component: $action" >&2; exit 2; }
if [[ $action == all ]]; then python3 "$ROOT/oracle/control.py" incomplete; fi

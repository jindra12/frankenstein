#!/usr/bin/env bash
# Acquisition only: no runtime registration, service control or model loading.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
if [[ $# == 0 ]]; then
    set -- mirothinker hy-mt2 gemma4 ling paddleocr molmo3 unlimited-svg trellis2
fi
for component in "$@"; do
    case "$component" in mirothinker|hy-mt2|gemma4|ling|paddleocr|molmo3|unlimited-svg|trellis2) ;;
        *) echo "Unreviewed specialist: $component" >&2; exit 2 ;;
    esac
done
mkdir -p "$ROOT/.oracle/logs/specialists"
for component in "$@"; do
    log="$ROOT/.oracle/logs/specialists/$component.log"
    echo "Downloading pinned $component artifacts; log: $log"
    "$ROOT/install.sh" "$component-artifacts" > "$log" 2>&1
    echo "$component: full artifact checksums verified; not loaded."
done

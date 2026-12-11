#!/usr/bin/env bash
# Upgrade stock upstream Magnitude without changing checkpoints or model settings.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
# No argument selects the newest stable upstream release.
version=${1:-}
if [[ -z $version ]]; then
    version=$(python3 scripts/upgrade-magnitude.py latest latest)
fi
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 2
[[ ${2:-} == '' || ${2:-} == --stage-only ]] || exit 2
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'Only Linux x86_64 is validated.' >&2; exit 3; }
mkdir -p .oracle/downloads
exec 9>.oracle/magnitude-upgrade.lock
flock -n 9 || { echo 'Another Magnitude upgrade is running.' >&2; exit 1; }
if python3 scripts/upgrade-magnitude.py current "$version"; then
    echo "Stock Magnitude $version is already deployed; nothing to change. Check the recorded benchmark report for any known upstream failures."
    exit 0
fi
python3 scripts/upgrade-magnitude.py stage "$version"
bash modules/30-magnitude.sh
python3 scripts/upgrade-magnitude.py activate "$version"
if [[ ${2:-} == --stage-only ]]; then
    echo 'Stock release staged and pinned; running processes are unchanged. Rerun without --stage-only to apply at idle.'
    exit 0
fi
python3 scripts/upgrade-magnitude.py reload "$version"
validation_status=0
ORACLE_VALIDATION_TIMEOUT=600 python3 scripts/validate-magnitude-release.py || validation_status=$?
python3 scripts/validate-magnitude-row-budget.py || validation_status=1
python3 scripts/upgrade-magnitude.py record "$version"
if [[ $validation_status != 0 ]]; then
    echo "Stock Magnitude $version is deployed, but regression checks failed. See benchmarks; no patch was added." >&2
    exit "$validation_status"
fi
echo "Stock Magnitude $version deployed; chat/tool/vision/draft and boundary checks completed. Review the benchmark reports, including any known failures, and commit the lock and evidence."

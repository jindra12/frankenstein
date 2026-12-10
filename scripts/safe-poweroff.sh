#!/usr/bin/env bash
# Save private state and shut down; memory changes require an explicit opt-in flag.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
check_only=0
stage_memory=0
for argument in "$@"; do
    case $argument in
        --check) check_only=1 ;;
        --stage-4g-profile) stage_memory=1 ;;
        *) echo 'Usage: safe-poweroff.sh [--check] [--stage-4g-profile]' >&2; exit 2 ;;
    esac
done
[[ -f "$ROOT/docs/REBOOT-CHECKPOINT.md" && -f "$ROOT/.oracle/backups/PRE-REBOOT-LATEST" ]] || { echo 'Save the restart checkpoint and backups first.' >&2; exit 3; }
if pgrep -x 'apt|apt-get|dpkg|uv|curl|unattended-upgr' >/dev/null; then
    echo 'A package/download process is active; refusing shutdown.' >&2; exit 3
fi
if [[ $check_only == 1 ]]; then
    git -C "$ROOT" diff --check
    "$ROOT/scripts/unified-memory-setup.sh" --plan
    echo 'Read-only checks passed; no boot configuration changed and no shutdown requested.'
    exit 0
fi
[[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the owner account.' >&2; exit 3; }
[[ -z $(runuser -u "$SUDO_USER" -- git -C "$ROOT" status --porcelain --untracked-files=all) ]] || { echo 'Commit or ignore all repository changes before shutdown.' >&2; exit 3; }
runuser -u "$SUDO_USER" -- "$ROOT/scripts/save-restart-checkpoint.sh"
if [[ $stage_memory == 1 ]]; then
    "$ROOT/scripts/unified-memory-setup.sh" --stage-for-bios-change
    printf '%s\n' 'Next power-on: Esc -> Advanced -> GFX Configuration -> UMA_SPECIFIED -> UMA Frame Buffer Size -> 4G -> Save & Exit.'
else
    echo 'Memory boot settings remain unchanged.'
fi
sync
systemctl poweroff

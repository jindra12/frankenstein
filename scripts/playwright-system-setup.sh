#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 ]] || { echo 'Run this system dependency phase with sudo.' >&2; exit 2; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(dpkg --print-architecture) == amd64 ]] || {
    echo 'This dependency pin is validated for Ubuntu 26.04 amd64 only.' >&2; exit 3;
}
mapfile -t packages < <(python3 - "$ROOT/config/playwright-system-packages.lock.json" <<'PY'
import json,sys
for name,version in json.load(open(sys.argv[1]))['packages'].items():print(name+'='+version)
PY
)
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${packages[@]}"
# Ubuntu restricts unprivileged user namespaces. Grant the pinned Chromium
# executables that capability, without changing the system-wide restriction.
profile=/etc/apparmor.d/oracle-playwright
backup=/var/lib/oracle/backups/playwright
install -d -m 0700 "$backup"
if [[ -f $profile && ! -f $backup/oracle-playwright.previous ]]; then
    cp -a "$profile" "$backup/oracle-playwright.previous"
fi
temporary=$(mktemp)
trap 'rm -f -- "$temporary"' EXIT
cat > "$temporary" <<EOF
abi <abi/4.0>,
include <tunables/global>
profile oracle-playwright-chromium "$ROOT/.oracle/cache/playwright/chromium-1255/chrome-linux64/chrome" flags=(unconfined) {
  userns,
}
profile oracle-playwright-headless "$ROOT/.oracle/cache/playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell" flags=(unconfined) {
  userns,
}
EOF
apparmor_parser --preprocess "$temporary" >/dev/null
install -m 0644 "$temporary" "$profile"
apparmor_parser -r "$profile"
echo 'Pinned browser libraries installed and exact Chromium executables allowed to use their sandbox. System-wide user namespace restrictions remain enabled.'

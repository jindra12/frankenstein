#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Enable owner linger with the core installer first.' >&2; exit 3; }
mkdir -p "$ROOT/.oracle/browser-workspace/artifacts" "$HOME/.config/systemd/user"
chmod 0700 "$ROOT/.oracle/browser-workspace"
unit="$HOME/.config/systemd/user/oracle-playwright.service"
cat > "$unit" <<EOF
[Unit]
Description=Oracle official Playwright MCP (sandboxed isolated browser)
After=network.target

[Service]
Type=simple
WorkingDirectory=$ROOT/.oracle/browser-workspace
ExecStart=$ROOT/scripts/run-playwright.sh
Restart=on-failure
RestartSec=5
UMask=0077
# Chromium must enter its exact AppArmor userns profile on exec. Setting NNP
# on the outer launcher prevents that transition on Ubuntu; Chromium applies
# its own renderer sandbox instead. The service remains an unprivileged user.
NoNewPrivileges=no
# User-service mount namespaces interfere with the Chromium AppArmor userns
# transition on this host. Rely on Chromium's verified sandbox, a dedicated
# anonymous workspace/profile, and the WebUI read-tool filter instead.
PrivateTmp=no
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6

[Install]
WantedBy=default.target
EOF
systemd-analyze --user verify "$unit"
systemctl --user daemon-reload
systemctl --user enable --now oracle-playwright.service
systemctl --user is-active oracle-playwright.service

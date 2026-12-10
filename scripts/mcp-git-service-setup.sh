#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID -ne 0 ]] || { echo 'Run as the installation owner, not root.' >&2; exit 2; }
[[ $(loginctl show-user "$USER" -p Linger --value) == yes ]] || { echo 'Unattended startup requires owner linger enabled by the core installer.' >&2; exit 3; }
mkdir -p "$HOME/.config/systemd/user"
unit="$HOME/.config/systemd/user/oracle-mcp-git.service"
cat > "$unit" <<EOF
[Unit]
Description=Oracle official Git MCP (repository confined, loopback)
After=network.target

[Service]
Type=simple
WorkingDirectory=$ROOT
ExecStart=$ROOT/scripts/run-mcp-git.sh
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=read-only
ReadOnlyPaths=$ROOT

[Install]
WantedBy=default.target
EOF
systemd-analyze --user verify "$unit"
systemctl --user daemon-reload
systemctl --user enable --now oracle-mcp-git.service
systemctl --user is-active oracle-mcp-git.service

#!/usr/bin/env bash
# Bring ComfyUI back up after comfyui-kill.sh (or any stop). Waits until the
# API answers before reporting success.
set -Eeuo pipefail

systemctl --user start oracle-comfyui.service

for i in $(seq 1 60); do
    sleep 2
    if curl -s -m 3 http://127.0.0.1:8188/system_stats >/dev/null 2>&1; then
        echo "== ComfyUI is up =="
        free -g | awk 'NR==2{print "MemAvailable:", $7, "GB"}'
        exit 0
    fi
done

echo "== ComfyUI did not answer within 120s ==" >&2
journalctl --user -u oracle-comfyui.service -n 20 --no-pager >&2
exit 1
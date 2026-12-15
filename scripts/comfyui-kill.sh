#!/usr/bin/env bash
# Emergency button: hard-shutdown ALL ComfyUI activity, no mercy, no waiting.
# Kills the service, every render job in the queue, every poller/wrapper the
# oracle tooling spawned, and frees the GPU-backed RAM it was pinning.
# Safe to run anytime; idempotent.
set -Eeuo pipefail

echo "== comfyui-kill: full shutdown =="

# 1. Stop the systemd unit (main.py + children).
systemctl --user stop oracle-comfyui.service 2>/dev/null || true

# 2. Kill anything still holding the port or running main.py from the source dir.
for pid in $(pgrep -f "ComfyUI-96489a738aa2b10cf8505d63348543d5d9e0595a/main.py" || true); do
    kill -9 "$pid" 2>/dev/null && echo "killed comfy main $pid" || true
done

# 3. Kill every orphaned test/poller/nohup wrapper this repo spawned.
for pat in "test_s2v.py" "test_funcc.py" "oracle.*comfy" ; do
    for pid in $(pgrep -f "$pat" || true); do
        # never kill ourselves
        [[ "$pid" == "$$" ]] && continue
        kill -9 "$pid" 2>/dev/null && echo "killed $pat pid $pid" || true
    done
done

# 4. Wipe the server-side queue so nothing resurrects on next start.
curl -s -X POST http://127.0.0.1:8188/queue 2>/dev/null >/dev/null || true

sleep 1
free -g | head -2
echo "== done. GPU/RAM pinned by ComfyUI is released. Restart with:"
echo "   systemctl --user start oracle-comfyui.service"
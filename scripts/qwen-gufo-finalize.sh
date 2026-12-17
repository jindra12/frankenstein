#!/usr/bin/env bash
# Detach old Qwen variants through Magnitude's official CLI after Gufo passes.
# No weights, model headers, histories, Inkling or Flash Next are deleted.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import json, pathlib, sys
r=pathlib.Path(sys.argv[1]); j=json.loads((r/'.oracle/registry/qwen4-runtime.json').read_text())
assert j['runtime'].startswith('gufo-') and j['actual_inference_validated'], 'Validate Gufo first'
PY
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
cli="$HOME/.magnitude/bin/magnitude"
cleanup_pid=''
cleanup() { if [[ -n $cleanup_pid ]]; then kill -TERM "$cleanup_pid" 2>/dev/null || true; wait "$cleanup_pid" 2>/dev/null || true; fi; }
trap cleanup EXIT
if ! "$cli" models folders list --json >/dev/null 2>&1; then
  "$cli" serve > "$ROOT/.oracle/logs/magnitude-gufo-finalize.log" 2>&1 &
  cleanup_pid=$!
  for attempt in {1..30}; do
    "$cli" models folders list --json >/dev/null 2>&1 && break
    sleep 1
  done
fi
python3 - "$ROOT" "$cli" <<'PY'
import json, pathlib, subprocess, sys
r=pathlib.Path(sys.argv[1]); cli=sys.argv[2]
def get(*args): return json.loads(subprocess.check_output([cli,*args,'--json'],text=True))
data=get('models','list','--all'); folders=set(); removed=[]
for m in data.get('models',[]):
    mid=m['modelId']; path=m.get('origin',{}).get('source',{}).get('path','')
    if mid.startswith('local:qwen4-') or pathlib.Path(path).name in ('tenet-v3','swift-heretic-q5','swift-heretic-q4-gufo'):
        assert path and (pathlib.Path(path).is_relative_to(r/'.oracle/models') or pathlib.Path(path)==r/'.oracle/specialists/swift-heretic-q4-gufo'), 'Unexpected external Qwen folder'
        subprocess.run([cli,'models','hide',mid,'--json'],check=True,stdout=subprocess.DEVNULL)
        folders.add(path); removed.append(mid)
watched=get('models','folders','list')
for item in watched['locations']:
    if item.get('kind')=='Folder':
        for p in item['paths']:
            if p['path'] in folders or pathlib.Path(p['path']).name in ('tenet-v3','swift-heretic-q5','swift-heretic-q4-gufo'):
                subprocess.run([cli,'models','folders','remove',p['path'],'--json'],check=True,stdout=subprocess.DEVNULL)
visible=get('models','list')
assert not any(m['modelId'].startswith('local:qwen4-') or pathlib.Path(m.get('origin',{}).get('source',{}).get('path','')).name in ('tenet-v3','swift-heretic-q5','swift-heretic-q4-gufo') for m in visible.get('models',[]))
print(json.dumps({'removed_from_magnitude':removed,'detached_folders':sorted(folders),'weights_deleted':False}))
PY

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);lock=root/'config/nanbeige.lock.json';manifest=json.loads(lock.read_text());registry=json.loads((root/'.oracle/registry'/f"{manifest['id']}.json").read_text())
assert registry['manifest_sha256']==hashlib.sha256(lock.read_bytes()).hexdigest()
for item in manifest['artifacts']:
    path=root/'.oracle/models'/manifest['id']/item['filename'];assert path.is_file() and not path.is_symlink() and path.stat().st_size==item['bytes']
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==item['sha256']
PY
python3 "$ROOT/oracle/control.py" guard --ram-bytes 16000000000
if curl --fail --silent --max-time 2 http://127.0.0.1:10104/health >/dev/null; then
    echo 'Port 10104 is already in use; stop its test/backend process before registration.' >&2
    exit 3
fi
"$ROOT/scripts/run-nanbeige.sh" > "$ROOT/.oracle/nanbeige-validation-server.log" 2>&1 &
backend_pid=$!
cleanup() { kill -TERM "$backend_pid" 2>/dev/null || true; wait "$backend_pid" 2>/dev/null || true; }
trap cleanup EXIT
for ((attempt=0;attempt<60;attempt++)); do
    if curl --fail --silent --max-time 2 http://127.0.0.1:10104/health >/dev/null; then break; fi
    kill -0 "$backend_pid" 2>/dev/null || { tail -25 "$ROOT/.oracle/nanbeige-validation-server.log"; exit 1; }
    sleep 1
done
python3 "$ROOT/scripts/validate-nanbeige.py"
cleanup
trap - EXIT
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);sys.path.insert(0,str(root/'oracle'));from control import atomic_json
report=root/'.oracle/benchmarks/nanbeige-native.json';assert json.loads(report.read_text())['passed']
atomic_json(root/'.oracle/registry/nanbeige-runtime.json',{'id':'nanbeige-heretic','runtime_model_id':'nanbeige','processor':'cpu','context':262144,'actual_inference_validated':True,'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest(),'limitations':json.loads(report.read_text())['limitations']})
PY
python3 "$ROOT/scripts/configure-llama-swap.py"
"$ROOT/scripts/run-llama-swap.sh" -validate

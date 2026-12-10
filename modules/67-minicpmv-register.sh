#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);lock=root/'config/minicpmv.lock.json';manifest=json.loads(lock.read_text());registry=json.loads((root/'.oracle/registry'/f"{manifest['id']}.json").read_text())
assert registry['manifest_sha256']==hashlib.sha256(lock.read_bytes()).hexdigest()
for item in manifest['artifacts']:
    path=root/'.oracle/models'/manifest['id']/item['filename'];assert path.is_file() and not path.is_symlink() and path.stat().st_size==item['bytes']
    with path.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==item['sha256']
PY
python3 "$ROOT/oracle/control.py" guard --ram-bytes 7000000000
if curl --fail --silent --max-time 2 http://127.0.0.1:10105/health >/dev/null; then
    echo 'Port 10105 is already in use; stop its test/backend process before registration.' >&2
    exit 3
fi
"$ROOT/scripts/run-minicpmv.sh" > "$ROOT/.oracle/minicpmv-validation-server.log" 2>&1 &
backend_pid=$!
cleanup() { kill -TERM "$backend_pid" 2>/dev/null || true; wait "$backend_pid" 2>/dev/null || true; }
trap cleanup EXIT
for ((attempt=0;attempt<60;attempt++)); do
    if curl --fail --silent --max-time 2 http://127.0.0.1:10105/health >/dev/null; then break; fi
    kill -0 "$backend_pid" 2>/dev/null || { tail -25 "$ROOT/.oracle/minicpmv-validation-server.log"; exit 1; }
    sleep 1
done
python3 "$ROOT/scripts/validate-endpoint.py" --base-url http://127.0.0.1:10105/v1 --model minicpm-v --vision --output "$ROOT/.oracle/benchmarks/minicpmv-functional.json"
cleanup
trap - EXIT
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]);sys.path.insert(0,str(root/'oracle'));from control import atomic_json
report=root/'.oracle/benchmarks/minicpmv-functional.json';assert json.loads(report.read_text())['passed']
atomic_json(root/'.oracle/registry/minicpmv-runtime.json',{'id':'minicpm-v-abliterated-disinhibited','runtime_model_id':'minicpm-v','processor':'cpu','context':262144,'actual_inference_validated':True,'report_sha256':hashlib.sha256(report.read_bytes()).hexdigest()})
PY
python3 "$ROOT/scripts/configure-llama-swap.py"
"$ROOT/scripts/run-llama-swap.sh" -validate

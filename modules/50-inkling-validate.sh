#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
model_id=$(python3 - "$ROOT/.oracle/registry/inkling-runtime.json" <<'PY'
import json,sys
print(json.load(open(sys.argv[1]))['runtime_model_id'])
PY
)
python3 "$ROOT/scripts/validate-endpoint.py" --base-url http://127.0.0.1:10106/inference/v1 \
    --model "$model_id" --output "$ROOT/.oracle/benchmarks/inkling-functional.json" --vision --automatic-tools --reasoning-effort none
python3 - "$ROOT" "$model_id" <<'PY'
import json,pathlib,sys
root=pathlib.Path(sys.argv[1]);report=root/'.oracle/benchmarks/inkling-functional.json'
assert json.loads(report.read_text())['passed']
registry=root/'.oracle/registry/inkling-runtime.json';data=json.loads(registry.read_text())
assert data['runtime_model_id']==sys.argv[2]
data['actual_inference_validated']=True
registry.write_text(json.dumps(data,indent=2)+'\n')
(root/'.oracle/registry/inkling-validated.json').write_text(json.dumps({'model':sys.argv[2],'passed':True,'report':str(report)})+'\n')
PY

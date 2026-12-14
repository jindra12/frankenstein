#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
model=$(python3 - "$ROOT/.oracle/registry/qwen4-runtime.json" <<'PY'
import json,sys
print(json.load(open(sys.argv[1]))['runtime_model_id'])
PY
)
base=http://127.0.0.1:10100/inference/v1
controls=()
if [[ $model == qwen4 ]]; then base=http://127.0.0.1:10107/v1; controls+=(--automatic-tools); fi
python3 "$ROOT/scripts/validate-endpoint.py" --base-url "$base" \
    --model "$model" --output "$ROOT/.oracle/benchmarks/qwen4-functional.json" --vision "${controls[@]}"
python3 - "$ROOT" "$model" <<'PY'
import json,pathlib,sys
root=pathlib.Path(sys.argv[1]);report=root/'.oracle/benchmarks/qwen4-functional.json'
assert json.loads(report.read_text())['passed']
registry=root/'.oracle/registry/qwen4-runtime.json';data=json.loads(registry.read_text())
assert data['runtime_model_id']==sys.argv[2]
data['actual_inference_validated']=True
registry.write_text(json.dumps(data,indent=2)+'\n')
(root/'.oracle/registry/qwen4-validated.json').write_text(json.dumps({'model':sys.argv[2],'passed':True,'report':str(report)})+'\n')
PY

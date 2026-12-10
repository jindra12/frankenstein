#!/usr/bin/env python3
"""Register the verified SC117 model and runtime-compatible shared Q8 MTP."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'oracle'))
from control import atomic_json
lock_path=root/'config/flash-next.lock.json';lock=json.loads(lock_path.read_text())
registry=json.loads((root/'.oracle/registry'/f"{lock['id']}.json").read_text())
assert registry['manifest_sha256']==hashlib.sha256(lock_path.read_bytes()).hexdigest()
folder=root/'.oracle/models'/lock['id']
for artifact in lock['artifacts']:
    path=folder/artifact['filename'];assert path.is_file() and not path.is_symlink() and path.stat().st_size==artifact['bytes']
binary=Path.home()/'.magnitude/bin/magnitude'
subprocess.run([str(binary),'models','folders','add',str(folder)],check=True)
data=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],text=True))
candidates=[m for m in data['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder) and 'iq3_s' in m['modelId'].lower()]
assert len(candidates)==1,'Expected the exact local IQ3_S Flash Next shard pair'
model_id=candidates[0]['modelId']
subprocess.run([str(binary),'models','context',model_id,'256k'],check=True)
subprocess.run([str(binary),'models','drafter',model_id,str(folder/'mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf')],check=True)
runtime_path=root/'.oracle/registry/flash-next-runtime.json'
configuration={'id':lock['id'],'runtime_model_id':model_id,'processor':'gpu','runtime':'magnitude-0.3.23-vulkan','conversation_context':262144,'auxiliary_mtp':'shared-Q8_0','actual_inference_validated':False,'expert_offload_target_gib':[20,40]}
# Registration is reusable: preserve evidence only for this exact configuration
# and an unchanged, successful functional report.
if runtime_path.exists():
    prior=json.loads(runtime_path.read_text())
    report=Path(prior.get('validated_report',''))
    same=all(prior.get(key)==value for key,value in configuration.items() if key!='actual_inference_validated')
    if same and prior.get('actual_inference_validated') and report.is_file():
        digest=hashlib.sha256(report.read_bytes()).hexdigest()
        evidence=json.loads(report.read_text())
        if digest==prior.get('report_sha256') and evidence.get('passed'):
            configuration.update(actual_inference_validated=True,validated_report=str(report),report_sha256=digest)
atomic_json(runtime_path,configuration)
print(model_id)

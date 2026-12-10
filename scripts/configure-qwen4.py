#!/usr/bin/env python3
"""Assemble pinned Qwen4 sidecar and register its exact local runtime ID."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json
from artifacts import matches
lock=json.loads((ROOT/'config/qwen4.lock.json').read_text())
folder=ROOT/'.oracle/models'/lock['id']
for artifact in lock['artifacts']:
    assert matches(folder/artifact['filename'],artifact),'Verify qwen4-artifacts before registering'
core=next(p for p in folder.glob('*00001-of-00002.gguf'))
table=folder/'Qwen4-35B-A3B-ngram-Q8_0.gguf'
sidecar=folder/core.name.replace('00001-of-00002','00002-of-00002')
if sidecar.is_symlink():
    assert sidecar.resolve()==table.resolve(),'Unexpected Qwen4 sidecar target'
elif sidecar.exists():
    raise SystemExit('Refusing to overwrite an existing Qwen4 sidecar')
else:
    sidecar.symlink_to(table.name)
binary=Path.home()/'.magnitude/bin/magnitude'
subprocess.run([str(binary),'models','folders','add',str(folder)],check=True)
data=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],text=True))
candidates=[m for m in data['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder)
            and m['presentation']['variantLabel']=='IQ3_XXS']
assert len(candidates)==1,'Expected the exact pinned local Qwen4 IQ3_XXS variant'
model_id=candidates[0]['modelId']
subprocess.run([str(binary),'models','context',model_id,'512k'],check=True)
subprocess.run([str(binary),'models','drafter',model_id,'built-in'],check=True)
atomic_json(ROOT/'.oracle/registry/qwen4-runtime.json',{
    'id':lock['id'],'runtime_model_id':model_id,'processor':'gpu',
    'runtime':'magnitude-0.3.23-vulkan','conversation_context':65536,
    'deep_context_target':524288,'deep_context_validated':False,
    'ssd_ngram_placement_validated':False})
print(model_id)

#!/usr/bin/env python3
"""Register the verified files; discover the runtime ID instead of inventing it."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json

binary=Path.home()/'.magnitude/bin/magnitude'
folder=ROOT/'.oracle/models/inkling-v3-1'
subprocess.run([str(binary),'models','folders','add',str(folder)],check=True)
models=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],text=True))
candidates=[m for m in models['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder)
            and m['presentation']['variantLabel']=='Q4_K_M'
            and 'v3.1' in m['presentation']['displayName']]
assert len(candidates)==1,'Expected exactly one verified Inkling v3.1 Q4 model'
model_id=candidates[0]['modelId']
subprocess.run([str(binary),'models','context',model_id,'64k'],check=True)
subprocess.run([str(binary),'models','drafter',model_id,str(folder/'Inkling-2-Mini-DFlash2-BF16.gguf')],check=True)
atomic_json(ROOT/'.oracle/registry/inkling-runtime.json',{
    'id':'inkling-v3-1','runtime_model_id':model_id,'processor':'gpu',
    'runtime':'magnitude-0.3.23-vulkan','conversation_context':65536,
    'deep_context_target':1048576,'deep_context_validated':False})
print(model_id)

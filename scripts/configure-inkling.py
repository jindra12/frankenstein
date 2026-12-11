#!/usr/bin/env python3
"""Register the verified files; discover the runtime ID instead of inventing it."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import datetime

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json
from artifacts import matches

binary=Path.home()/'.magnitude/bin/magnitude'
lock=json.loads((ROOT/'config/inkling.lock.json').read_text())
runtime_pin=json.loads((ROOT/'config/magnitude.lock.json').read_text())
folder=ROOT/'.oracle/models'/lock['id']
for artifact in lock['artifacts']:
    assert matches(folder/artifact['filename'],artifact),'Verify inkling-artifacts first'
roles={a['role']:folder/a['filename'] for a in lock['artifacts']}
environment={**os.environ,'XDG_RUNTIME_DIR':'/run/user/'+str(os.getuid()),
             'DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/'+str(os.getuid())+'/bus',
             'MAGNITUDE_DEV_DATA_DIR':str(ROOT/'.oracle/magnitude-isolation/inkling'),
             'MAGNITUDE_DEV_PORT':'10106'}
subprocess.run([str(binary),'models','folders','add',str(folder)],env=environment,check=True)
for attempt in range(60):
    models=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],env=environment,text=True))
    settled=models.get('preparation',{}).get('assessment',{}).get('complete',False)
    rejected=[m for m in models.get('unsupported',[]) if m.get('origin',{}).get('source',{}).get('path')==str(folder)]
    if settled and rejected:raise RuntimeError('Native compatibility rejection: '+str(rejected))
    candidates=[m for m in models['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder)
                and m.get('servingState',{}).get('metadata',{}).get('architecture')=='inkling2_loop']
    if settled and len(candidates)==1:break
    time.sleep(2)
assert len(candidates)==1,'Expected exactly one pinned Inkling model'
model_id=candidates[0]['modelId']
subprocess.run([str(binary),'models','context',model_id,'512k'],env=environment,check=True)
subprocess.run([str(binary),'models','drafter',model_id,str(roles['dflash2_bf16'])],env=environment,check=True)
assessment_result=json.loads(subprocess.check_output([str(binary),'models','show',model_id,'--json'],env=environment,text=True))
assessment=assessment_result['model']
assert assessment['drafter']['verdict']['_tag']=='Bound' and assessment['drafter']['verdict']['method']['_tag']=='DFlash2'
registry=ROOT/'.oracle/registry/inkling-runtime.json'
previous=json.loads(registry.read_text()) if registry.exists() else {}
# Remove fields specific to the abandoned ShortThink checkpoint.
for key in ('dspark_file','dspark_native_compatible','dspark_native_rejection','dflash2_inference_validated'):
    previous.pop(key,None)
if previous and previous.get('runtime_model_id')!=model_id:
    backup=ROOT/'.oracle/backups/inkling-switch'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup.mkdir(parents=True,mode=0o700)
    shutil.copy2(registry,backup/registry.name)
    marker=ROOT/'.oracle/registry/inkling-validated.json'
    if marker.exists():
        shutil.copy2(marker,backup/marker.name)
        marker.unlink()
atomic_json(registry,{**previous,
    'id':lock['id'],'runtime_model_id':model_id,'processor':'gpu',
    'runtime':'magnitude-'+runtime_pin['version']+'-vulkan','conversation_context':65536,
    'deep_context_target':524288,'deep_context_validated':False,
    'checkpoint_source':lock['source'],'quantization':'Q4_K_M',
    'runtime_quantization_label':candidates[0]['presentation']['variantLabel'],
    'vision_projector':str(roles['vision_projector']),
    'dflash2_file':str(roles['dflash2_bf16']),'speculation_default':'DFlash2',
    'actual_inference_validated':False,
    'drafter_candidates':assessment_result.get('drafterCandidates',[])})
print(model_id)

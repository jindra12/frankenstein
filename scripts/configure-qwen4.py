#!/usr/bin/env python3
"""Register the pinned owner-selected Qwen checkpoint using its discovered native ID."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
os.umask(0o077)
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json
from artifacts import matches
lock=json.loads((ROOT/'config/qwen4.lock.json').read_text())
if lock['runtime_target'].startswith('Gufo'):
    subprocess.run([sys.executable,str(ROOT/'scripts/configure-qwen-gufo.py')],check=True)
    raise SystemExit(0)
folder=ROOT/'.oracle'/lock.get('storage_class','models')/lock['id']
for artifact in lock['artifacts']:
    assert matches(folder/artifact['filename'],artifact),'Verify qwen4-artifacts before registering'
    with (folder/artifact['filename']).open('rb') as stream:
        assert stream.read(4)==b'GGUF','Invalid GGUF magic: '+artifact['filename']
    (folder/artifact['filename']).chmod(0o444)
by_role={artifact['role']:artifact for artifact in lock['artifacts']}
binary=Path.home()/'.magnitude/bin/magnitude'
subprocess.run([str(binary),'models','folders','add',str(folder)],check=True)
quantization=lock.get('quantization','')
for attempt in range(60):
    data=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],text=True))
    settled=not data.get('initializing',False) and data.get('preparation',{}).get('assessment',{}).get('complete',False)
    candidates=[m for m in data['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder)]
    rejected=[m for m in data.get('unsupported',[]) if m.get('origin',{}).get('source',{}).get('path')==str(folder)]
    if settled and rejected:raise RuntimeError('Native compatibility rejection: '+str(rejected))
    if settled and len(candidates)==1:break
    time.sleep(2)
assert len(candidates)==1,'Expected exactly one local variant from the pinned Qwen folder'
model=candidates[0]
if quantization:
    assert model['presentation']['variantLabel']==lock.get('runtime_quantization_label',quantization),\
        'Unexpected native variant label: '+model['presentation']['variantLabel']
model_id=model['modelId']
subprocess.run([str(binary),'models','context',model_id,'512k'],check=True)
subprocess.run([str(binary),'models','drafter',model_id,'built-in'],check=True)
registry=ROOT/'.oracle/registry/qwen4-runtime.json'
pin=json.loads((ROOT/'config/magnitude.lock.json').read_text())
mtp_artifact=by_role.get('mtp_q8')
atomic_json(registry,{'id':lock['id'],'runtime_model_id':model_id,'processor':'gpu',
    'runtime':'magnitude-'+pin['version']+'-vulkan',
    'conversation_context':lock['conversation_context_target'],
    'deep_context_target':lock['deep_context_target'],'deep_context_validated':False,
    'checkpoint_source':lock['source'], 'quantization':quantization or model['presentation']['variantLabel'],
    'vision_projector':str(folder/by_role['vision_projector']['filename']),
    'mtp_file':str(folder/mtp_artifact['filename']) if mtp_artifact else None,
    'speculation_default':'native-mtp','actual_inference_validated':False})
print(model_id)

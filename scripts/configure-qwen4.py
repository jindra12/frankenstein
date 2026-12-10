#!/usr/bin/env python3
"""Register the pinned two-shard Qwen checkpoint without substituting its table."""
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
os.umask(0o077)
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json
from artifacts import matches
lock=json.loads((ROOT/'config/qwen4.lock.json').read_text())
folder=ROOT/'.oracle/models'/lock['id']
for artifact in lock['artifacts']:
    assert matches(folder/artifact['filename'],artifact),'Verify qwen4-artifacts before registering'
by_role={artifact['role']:artifact for artifact in lock['artifacts']}
core=folder/by_role['weights']['filename']
precision=lock.get('ngram_precision_selected','BF16')
table_artifact=by_role['ngram_bf16' if precision=='BF16' else 'ngram_q8']
table=folder/table_artifact['filename']
assert table.name==core.name.replace('00001-of-00002','00002-of-00002')
if precision=='BF16':assert table_artifact['provenance']['byte_identical']
else:assert precision=='Q8_0' and lock['ngram_fallback_approved']
binary=Path.home()/'.magnitude/bin/magnitude'
subprocess.run([str(binary),'models','folders','add',str(folder)],check=True)
for attempt in range(30):
    data=json.loads(subprocess.check_output([str(binary),'models','list','--all','--json'],text=True))
    settled=not data.get('initializing',False) and data.get('preparation',{}).get('assessment',{}).get('complete',False)
    unsupported=[m for m in data.get('unsupported',[]) if m.get('origin',{}).get('source',{}).get('path')==str(folder)]
    if settled and unsupported:raise RuntimeError('Native compatibility rejection: '+str(unsupported))
    candidates=[m for m in data['models'] if m.get('origin',{}).get('source',{}).get('path')==str(folder)
                and m['presentation']['variantLabel']=='IQ3_XXS']
    if settled and len(candidates)==1:break
    time.sleep(2)
assert len(candidates)==1,'Expected the exact pinned local Qwen4 IQ3_XXS variant'
model_id=candidates[0]['modelId']
subprocess.run([str(binary),'models','context',model_id,'512k'],check=True)
subprocess.run([str(binary),'models','drafter',model_id,'built-in'],check=True)
registry=ROOT/'.oracle/registry/qwen4-runtime.json'
previous=json.loads(registry.read_text()) if registry.exists() else {}
if previous and previous.get('runtime_model_id')!=model_id:
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    backup=ROOT/'.oracle/backups/qwen4-switch'/stamp
    backup.mkdir(parents=True,mode=0o700)
    for source in (registry,ROOT/'.oracle/registry/qwen4-validated.json'):
        if source.exists():shutil.copy2(source,backup/source.name)
    marker=ROOT/'.oracle/registry/qwen4-validated.json'
    if marker.exists():marker.unlink()
pin=json.loads((ROOT/'config/magnitude.lock.json').read_text())
atomic_json(registry,{**previous,
    'id':lock['id'],'runtime_model_id':model_id,'processor':'gpu',
    'runtime':'magnitude-'+pin['version']+'-vulkan',
    'conversation_context':lock['conversation_context_target'],
    'deep_context_target':lock['deep_context_target'],'deep_context_validated':False,
    'checkpoint_source':lock['source'], 'quantization':'IQ3_XXS',
    'ngram_precision':precision,'ngram_file':str(table),
    'ngram_fallback_approved':lock.get('ngram_fallback_approved',False),
    'vision_projector':str(folder/by_role['vision_projector']['filename']),
    'dflash2_file':str(folder/by_role['dflash2_bf16']['filename']),
    'speculation_default':'native-mtp','actual_inference_validated':False,
    'ssd_ngram_placement_validated':False})
print(model_id)

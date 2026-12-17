#!/usr/bin/env python3
"""Owner-requested serial smoke: unload Chonk, test/unload each Magnitude model, restore Chonk."""
import datetime
import json
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
if json.loads((ROOT/'config/qwen4.lock.json').read_text())['runtime_target'].startswith('Gufo'):
    raise SystemExit('This historical Magnitude Qwen smoke check is disabled: Qwen belongs to Gufo.')
BASE='http://127.0.0.1:10110'
report={'date':datetime.datetime.now(datetime.timezone.utc).isoformat(),'passed':False,'models':{},'execution':'strictly serial'}

def req(path,data=None):
    r=urllib.request.Request(BASE+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(r,timeout=240) as f:
        body=f.read()
        return json.loads(body) if body.startswith((b'{',b'[')) else body.decode()

def unload(model):
    req('/api/models/unload/'+model,{})
    status=next(m.get('status',{}).get('value') for m in req('/v1/models')['data'] if m['id']==model)
    assert status=='unloaded',(model,status)
    print(model,'unloaded',flush=True)

def chat(model,text):
    return req('/v1/chat/completions',{'model':model,'messages':[{'role':'user','content':text}],
                                     'max_tokens':192,'temperature':0})

unload('chonk')
try:
    for model,label in [('qwen4','Qwen'),('inkling','Inkling')]:
        start=time.monotonic()
        try:
            x=chat(model,f'Reply only with: {label} ready')
            record={'seconds_including_load':time.monotonic()-start,'response':x}
            report['models'][model]=record
            content=x['choices'][0]['message'].get('content') or ''
            print(model,repr(content),flush=True)
            assert 'ready' in content.lower(),x['choices']
            record['passed']=True
        finally:
            unload(model)
    report['passed']=True
finally:
    try:
        x=chat('chonk','Reply only with: Chonk ready')
        report['chonk_restored']=bool(x['choices'][0]['message'].get('content'))
        print('Chonk restored:',report['chonk_restored'],flush=True)
    finally:
        (ROOT/'benchmarks/magnitude-serial-smoke-2026-12-17.json').write_text(json.dumps(report,indent=2)+'\n')

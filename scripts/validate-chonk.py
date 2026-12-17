#!/usr/bin/env python3
"""Functional validation of the exact Chonk server: chat, tools, slots, GPU allocation."""
import json
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:10132'

def call(path, data=None):
    req=urllib.request.Request(BASE+path, data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as r:return json.load(r)

def available():
    return next(int(s.split()[1])*1024 for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))

report={'passed':False,'checkpoint':'AtomicChat/NemoChonk-Nano-95B-A7B-Preview-Uncensored-GGUF',
        'revision':json.loads((ROOT/'config/chonk.lock.json').read_text())['source']['revision'],
        'validation_scope':'Three allocated 512K slots, short inference and tool roundtrip. Full 512K input/persistent occupancy not tested.'}
try:
    report['slots']=call('/slots')
    assert len(report['slots'])==3,report['slots']
    assert all(s['n_ctx']==524288 for s in report['slots']),report['slots']
    msgs=[{'role':'system','content':'You are a concise helpful assistant. Use tools when asked.'},
          {'role':'user','content':'Say hello in one short sentence.'}]
    hello=call('/v1/chat/completions',{'model':'chonk','messages':msgs,'max_tokens':256,'temperature':0})
    report['chat']=hello
    assert hello['choices'][0]['finish_reason']!='length','Simple greeting did not finish in 256 tokens'
    assert 'hello' in (hello['choices'][0]['message'].get('content') or '').lower(),hello['choices']
    tools=[{'type':'function','function':{'name':'get_time','description':'Get current time','parameters':{'type':'object','properties':{},'required':[]}}}]
    msgs[-1]['content']='Call get_time now to learn the current time.'
    result=call('/v1/chat/completions',{'model':'chonk','messages':msgs,'tools':tools,'tool_choice':{'type':'function','function':{'name':'get_time'}},'max_tokens':256,'temperature':0})
    report['tool_call']=result
    msg=result['choices'][0]['message'];tc=msg.get('tool_calls') or []
    assert tc and tc[0]['function']['name']=='get_time',msg
    json.loads(tc[0]['function']['arguments'])
    msgs+=[msg,{'role':'tool','tool_call_id':tc[0]['id'],'content':'The time is 14:32 UTC.'}]
    reply=call('/v1/chat/completions',{'model':'chonk','messages':msgs,'tools':tools,'max_tokens':256,'temperature':0})
    report['tool_result']=reply
    assert '14:32' in (reply['choices'][0]['message'].get('content') or ''),reply['choices']
    report['mem_available_bytes']=available()
    report['gpu_memory']={str(p):int(p.read_text()) for p in Path('/sys/class/drm').glob('card*/device/mem_info_*_used')}
    assert sum(report['gpu_memory'].values())>40_000_000_000,'No expected GPU allocation'
    report['passed']=True
finally:
    (ROOT/'benchmarks/chonk-functional.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':report['passed'],'tokens_per_second':hello.get('timings',{}).get('predicted_per_second'),'mem_available_gb':report['mem_available_bytes']/1e9}))

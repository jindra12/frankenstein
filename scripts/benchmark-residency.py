#!/usr/bin/env python3
"""Measure managed GPU/NPU coexistence using synthetic inference requests."""
import concurrent.futures
import json
from pathlib import Path
import threading
import time
import urllib.request

root=Path(__file__).resolve().parents[1]
key=(root/'.oracle/secrets/oracle-api-key').read_text().strip()
headers={'Content-Type':'application/json','Authorization':'Bearer '+key}
stop=threading.Event();samples=[]
def monitor():
    while not stop.is_set():
        mem={x.split(':')[0]:int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines()}
        busy=[]
        for path in Path('/sys/class/drm').glob('card[0-9]*/device/gpu_busy_percent'):
            try:busy.append(int(path.read_text()))
            except OSError:pass
        samples.append({'available_bytes':mem['MemAvailable'],'gpu_busy_percent':busy})
        stop.wait(.1)
def api(path,body=None):
    request=urllib.request.Request('http://127.0.0.1:10110'+path,headers=headers,
        data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(request,timeout=900) as response:return json.load(response)
def inference(model):
    start=time.monotonic()
    body={'model':model,'messages':[{'role':'user','content':'I have 12 apples, give away 5, and buy 3 more. How many apples do I have? Answer with only the number.'}],
        'max_tokens':512,'temperature':0}
    if model=='gpt-oss':body['reasoning_effort']='low'
    data=api('/v1/chat/completions',body)
    choice=data['choices'][0];content=choice['message'].get('content') or ''
    return {'model':model,'seconds':time.monotonic()-start,'content':content,
        'passed':content.strip().rstrip('.')=='10' and choice.get('finish_reason')!='length','usage':data.get('usage'),'timings':data.get('timings')}
report={'models':['inkling','gpt-oss'],'operational_headroom_bytes':20_000_000_000,
    'scope':'Actual maintained-router GPU/NPU residency and concurrent short inference; not maximum-context certification'}
thread=threading.Thread(target=monitor,daemon=True);thread.start()
try:
    report['warmup']=[inference(model) for model in report['models']]
    report['running_after_warmup']=api('/running')
    sequential_start=time.monotonic()
    report['sequential']=[inference(model) for model in report['models']]
    report['sequential_seconds']=time.monotonic()-sequential_start
    concurrent_start=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        report['concurrent']=list(pool.map(inference,report['models']))
    report['concurrent_seconds']=time.monotonic()-concurrent_start
    report['running_after_concurrent']=api('/running')
    names={x['model'] for x in report['running_after_concurrent']['running']}
    report['both_resident']=set(report['models']).issubset(names)
    report['speedup']=report['sequential_seconds']/report['concurrent_seconds']
    report['passed']=report['both_resident'] and all(t['passed'] for group in ['warmup','sequential','concurrent'] for t in report[group])
except Exception as error:
    report.update(passed=False,error=str(error))
finally:
    stop.set();thread.join()
    report['minimum_available_ram_bytes']=min(x['available_bytes'] for x in samples)
    report['peak_gpu_busy_percent']=max((v for x in samples for v in x['gpu_busy_percent']),default=None)
    report['headroom_preserved']=report['minimum_available_ram_bytes']>=20_000_000_000
    report['passed']=report.get('passed',False) and report['headroom_preserved']
    path=root/'.oracle/benchmarks/inkling-gpt-residency.json';path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)

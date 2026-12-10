#!/usr/bin/env python3
"""Measure native Magnitude residency, physical memory and actual inference."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess
import threading
import time
import urllib.request

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--context',choices=['64k','1m'],default='64k');args=parser.parse_args()
cli=str(Path.home()/'.magnitude/bin/magnitude')
models={'inkling':'local:inkling-2-mini-unbound-v3.1-q4_k_m:f35bad78852c','qwen4':'local:qwen4-35b-a3b-gsq-rco-iq3_xxs:54d7665bd856'}
stop=threading.Event();pressure=threading.Event();samples=[]
report={'context_setting':args.context,'scope':'Configured capacity, model residency and short actual inference; not fully occupied 64K/1M prompts or additional independently live 64K sessions','phases':[],'passed':False}
output=root/f'.oracle/benchmarks/gpu-pair-{args.context}.json'

def sample():
    m={line.split(':',1)[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()}
    item={'time':time.monotonic(),'available':m['MemAvailable'],'swap_used':m['SwapTotal']-m['SwapFree']}
    for key in ['vram_total','vram_used','gtt_total','gtt_used']:
        item[key]=int((Path('/sys/class/drm/card0/device')/('mem_info_'+key)).read_text())
    item['gpu_busy']=int(Path('/sys/class/drm/card0/device/gpu_busy_percent').read_text())
    item['cgroup_current']=int(Path('/sys/fs/cgroup/oracle.slice/oracle-ai.slice/memory.current').read_text())
    return item

def monitor():
    while not stop.is_set():
        item=sample();samples.append(item)
        if item['available']<22_000_000_000:
            pressure.set()
            # Native cancellation/reclamation; never treat swap as a rescue for
            # an allocation that consumes the operational reserve.
            subprocess.run([cli,'models','stop'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
            break
        stop.wait(.1)

def command(*parts,timeout=600):
    assert not pressure.is_set(),'Stopped: live RAM approached the operational reserve'
    result=subprocess.run([cli,*parts,'--json'],capture_output=True,text=True,timeout=timeout)
    if result.returncode:raise RuntimeError(result.stderr[:1500] or result.stdout[:1500])
    return json.loads(result.stdout)

def states():
    listing=command('models','list','--all')
    return {name:next((m.get('acquisitionState',{}).get('residencyState',{}) for m in listing['models'] if m['modelId']==mid),{}) for name,mid in models.items()}

def persist():
    output.parent.mkdir(exist_ok=True,parents=True);output.write_text(json.dumps(report,indent=2)+'\n')

def infer(name,label,tokens=128):
    assert not pressure.is_set()
    body={'model':models[name],'messages':[{'role':'user','content':'Explain demand paging and the difference between physical RAM, GPU memory, file caching and swap. Use at least 300 words and start directly with the explanation.'}],'temperature':0,'max_tokens':tokens,'chat_template_kwargs':{'enable_thinking':False}}
    start=time.monotonic()
    req=urllib.request.Request('http://127.0.0.1:10100/inference/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=600) as response:data=json.load(response)
    content=data['choices'][0]['message'].get('content') or '';assert content.strip(),data
    seconds=time.monotonic()-start
    return {'model':name,'label':label,'seconds':seconds,'usage':data.get('usage'),'timings':data.get('timings'),'wall_output_tokens_per_second':data['usage']['completion_tokens']/seconds}

thread=threading.Thread(target=monitor,daemon=True);thread.start()
original={}
try:
    report['hardware']=command('hardware')['hardware'];report['baseline']=sample();report['initial_states']=states();persist()
    for name,mid in models.items():
        original[name]=command('models','context',mid)['current']
        if args.context=='1m':command('models','context',mid,'1m')
        start=time.monotonic();result=command('models','load',mid)
        report['phases'].append({'phase':'load-'+name,'seconds':time.monotonic()-start,'result':result,'states':states(),'sample':sample()});persist()
    for name in models:
        for label in ('first','warm'):
            # Consecutive requests: alternating models silently measures reloads.
            result=infer(name,label);report['phases'].append({'phase':label+'-inference','result':result,'states':states(),'sample':sample()});persist()
    start=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda name:infer(name,'concurrent'),models))
    report['phases'].append({'phase':'concurrent','seconds':time.monotonic()-start,'results':results,'states':states(),'sample':sample()})
    report['inference_passed']=not pressure.is_set()
    report['simultaneous_residency_passed']=all(state.get('_tag')=='Ready' for state in states().values())
    report['passed']=report['inference_passed'] and report['simultaneous_residency_passed']
except Exception as error:
    report['error']=str(error)
finally:
    if args.context=='1m':
        for name,choice in original.items():
            value=str(choice['tokens']) if choice.get('_tag')=='Fixed' else 'auto'
            try:command('models','context',models[name],value)
            except Exception as error:report.setdefault('restore_errors',[]).append(str(error))
    stop.set();thread.join(timeout=35)
    report['minimum_available_memory_bytes']=min(s['available'] for s in samples)
    report['peak_vram_bytes']=max(s['vram_used'] for s in samples)
    report['peak_gtt_bytes']=max(s['gtt_used'] for s in samples)
    report['maximum_gpu_busy_percent']=max(s['gpu_busy'] for s in samples)
    report['swap_used_before_bytes']=samples[0]['swap_used'];report['swap_used_after_bytes']=samples[-1]['swap_used']
    report['reserve_stop_triggered']=pressure.is_set()
    if report['minimum_available_memory_bytes']<20_000_000_000:report['passed']=False
    persist()
print(json.dumps({k:v for k,v in report.items() if k not in ['phases','hardware']},indent=2))
raise SystemExit(0 if report['passed'] else 1)

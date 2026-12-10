#!/usr/bin/env python3
"""Measure native Magnitude residency, physical memory and actual inference."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.request

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--context',choices=['64k','512k','1m'],default='64k');parser.add_argument('--isolated-inkling',action='store_true');parser.add_argument('--gpu-sysfs',type=Path);parser.add_argument('--through-router',action='store_true');args=parser.parse_args()
candidates={p.resolve() for p in Path('/sys/class/drm').glob('card[0-9]*/device') if (p/'mem_info_vram_total').exists() and (p/'vendor').read_text().strip()=='0x1002'}
assert args.gpu_sysfs or len(candidates)==1,'Specify --gpu-sysfs when there is not exactly one AMD GPU'
gpu=args.gpu_sysfs or candidates.pop()
cli=str(Path.home()/'.magnitude/bin/magnitude')
models={name:json.loads((root/'.oracle/registry'/f'{name}-runtime.json').read_text())['runtime_model_id'] for name in ('inkling','qwen4')}
def environment(name):
    if args.isolated_inkling and name=='inkling':
        return {**os.environ,'MAGNITUDE_DEV_DATA_DIR':str(root/'.oracle/magnitude-isolation/inkling'),'MAGNITUDE_DEV_PORT':'10106'}
    return None

stop=threading.Event();pressure=threading.Event();samples=[]
report={'context_setting':args.context,'scope':'Configured capacity, model residency and short actual inference; not fully occupied 64K/512K/1M prompts or additional independently live 64K sessions','phases':[],'passed':False}
output=root/f'.oracle/benchmarks/gpu-pair-{args.context}{"-isolated" if args.isolated_inkling else ""}{"-router" if args.through_router else ""}.json'

def sample():
    m={line.split(':',1)[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()}
    item={'time':time.monotonic(),'available':m['MemAvailable'],'swap_used':m['SwapTotal']-m['SwapFree']}
    for key in ['vram_total','vram_used','gtt_total','gtt_used']:
        item[key]=int((gpu/('mem_info_'+key)).read_text())
    item['gpu_busy']=int((gpu/'gpu_busy_percent').read_text())
    item['cgroup_current']=int(Path('/sys/fs/cgroup/oracle.slice/oracle-ai.slice/memory.current').read_text())
    return item

def monitor():
    last_lease=0
    while not stop.is_set():
        if time.monotonic()-last_lease>30:
            try:
                # Direct native requests do not renew llama-swap's parent TTL.
                with urllib.request.urlopen('http://127.0.0.1:10110/upstream/inkling/v1/models',timeout=5) as response:response.read()
            except Exception:pass
            last_lease=time.monotonic()
        item=sample();samples.append(item)
        if item['available']<22_000_000_000:
            pressure.set()
            # Native cancellation/reclamation; never treat swap as a rescue for
            # an allocation that consumes the operational reserve.
            for name in models:
                subprocess.run([cli,'models','stop'],env=environment(name),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
            break
        stop.wait(.1)

def command(*parts,timeout=600,env=None,restoring=False):
    assert restoring or not pressure.is_set(),'Stopped: live RAM approached the operational reserve'
    result=subprocess.run([cli,*parts,'--json'],capture_output=True,text=True,timeout=timeout,env=env)
    if result.returncode:raise RuntimeError(result.stderr[:1500] or result.stdout[:1500])
    return json.loads(result.stdout)

def states():
    result={}
    for name,mid in models.items():
        listing=command('models','list','--all',env=environment(name))
        result[name]=next((m.get('acquisitionState',{}).get('residencyState',{}) for m in listing['models'] if m['modelId']==mid),{})
    return result

def persist():
    output.parent.mkdir(exist_ok=True,parents=True);output.write_text(json.dumps(report,indent=2)+'\n')

def infer(name,label,tokens=128):
    assert not pressure.is_set()
    body={'model':name if args.through_router else models[name],'messages':[{'role':'user','content':'Explain demand paging and the difference between physical RAM, GPU memory, file caching and swap. Use at least 300 words and start directly with the explanation.'}],'temperature':0,'max_tokens':tokens,'chat_template_kwargs':{'enable_thinking':False}}
    start=time.monotonic()
    port=10106 if args.isolated_inkling and name=='inkling' else 10100
    url='http://127.0.0.1:10110/v1/chat/completions' if args.through_router else f'http://127.0.0.1:{port}/inference/v1/chat/completions'
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=600) as response:data=json.load(response)
    content=data['choices'][0]['message'].get('content') or '';assert content.strip(),data
    seconds=time.monotonic()-start
    return {'model':name,'label':label,'seconds':seconds,'usage':data.get('usage'),'timings':data.get('timings'),'wall_output_tokens_per_second':data['usage']['completion_tokens']/seconds}

thread=threading.Thread(target=monitor,daemon=True);thread.start()
original={}
try:
    report['hardware']=command('hardware')['hardware'];report['baseline']=sample();report['initial_states']=states();persist()
    report['hardware_by_model']={name:command('hardware',env=environment(name))['hardware'] for name in models}
    for name,hardware in report['hardware_by_model'].items():
        assert any(e.get('backend')=='vulkan' for a in hardware.get('accelerators',[]) for e in a.get('executors',[])),name+': Vulkan device absent; refuse CPU fallback'
    for name,mid in models.items():
        original[name]=command('models','context',mid,env=environment(name))['current']
        command('models','context',mid,args.context,env=environment(name))
        start=time.monotonic();result=command('models','load',mid,env=environment(name))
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
    final_states=states()
    report['gpu_execution_passed']=all(state.get('device',{}).get('backend')=='vulkan' for state in final_states.values() if state.get('_tag')=='Ready')
    report['simultaneous_residency_passed']=all(state.get('_tag')=='Ready' and state.get('device',{}).get('backend')=='vulkan' for state in final_states.values())
    report['passed']=report['inference_passed'] and report['simultaneous_residency_passed']
except Exception as error:
    report['error']=str(error)
finally:
    if original:
        for name,choice in original.items():
            value=str(choice['tokens']) if choice.get('_tag')=='Fixed' else 'auto'
            try:command('models','context',models[name],value,env=environment(name),restoring=True)
            except Exception as error:report.setdefault('restore_errors',[]).append(str(error))
    stop.set();thread.join(timeout=35)
    report['minimum_available_memory_bytes']=min(s['available'] for s in samples)
    report['peak_vram_bytes']=max(s['vram_used'] for s in samples)
    report['peak_gtt_bytes']=max(s['gtt_used'] for s in samples)
    report['maximum_gpu_busy_percent']=max(s['gpu_busy'] for s in samples)
    report['swap_used_before_bytes']=samples[0]['swap_used'];report['swap_used_after_bytes']=samples[-1]['swap_used']
    report['reserve_stop_triggered']=pressure.is_set()
    if report['minimum_available_memory_bytes']<20_000_000_000:report['passed']=False
    if report.get('restore_errors'):report['passed']=False
    persist()
print(json.dumps({k:v for k,v in report.items() if k not in ['phases','hardware']},indent=2))
raise SystemExit(0 if report['passed'] else 1)

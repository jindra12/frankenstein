#!/usr/bin/env python3
"""Measure warm sequential/concurrent execution; report actual tokens and timings."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import threading
import time
import urllib.request

parser=argparse.ArgumentParser()
parser.add_argument('--include-npu',action='store_true')
args=parser.parse_args()
ROOT = Path(__file__).resolve().parents[1]
endpoints = {
    'inkling_gpu': ('http://127.0.0.1:10100/inference/v1/chat/completions',
                    'local:inkling-2-mini-unbound-v3.1-q4_k_m:f35bad78852c', None),
    'minicpm5_cpu': ('http://127.0.0.1:10101/v1/chat/completions',
                     'MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf',
                     ROOT / '.oracle/secrets/minicpm5-api-key')}
if args.include_npu:
    endpoints['gpt_oss_npu']=('http://127.0.0.1:10102/v1/chat/completions','gpt-oss-heretic-npu:local',None)
stop = threading.Event()
samples = []
cpu_pid = None
for process in Path('/proc').glob('[0-9]*'):
    try:
        command = (process/'cmdline').read_bytes()
        if b'llama-server' in command and b'MiniCPM5-15B-A2.5B-Uncensored.Q4_K_M.gguf' in command:
            cpu_pid = int(process.name)
            break
    except OSError:
        pass
assert cpu_pid is not None, 'MiniCPM5 CPU process must be running'


def monitor():
    previous_cpu = None
    while not stop.is_set():
        mem = next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                   if line.startswith('MemAvailable:'))
        busy=[]
        for path in Path('/sys/class/drm').glob('card[0-9]*/device/gpu_busy_percent'):
            try: busy.append(int(path.read_text()))
            except OSError: pass
        fields=Path(f'/proc/{cpu_pid}/stat').read_text().rsplit(')',1)[1].split()
        cpu_seconds=(int(fields[11])+int(fields[12]))/os.sysconf('SC_CLK_TCK')
        now=time.monotonic()
        cpu_percent=0.0 if previous_cpu is None else 100*(cpu_seconds-previous_cpu[0])/(now-previous_cpu[1])
        previous_cpu=(cpu_seconds,now)
        samples.append({'memory_available_bytes':mem,'gpu_busy_percent':busy,'cpu_process_percent':cpu_percent})
        stop.wait(0.1)


def inference(name, trial, tokens=256):
    url,model,key=endpoints[name]
    headers={'Content-Type':'application/json'}
    if key: headers['Authorization']='Bearer '+key.read_text().strip()
    body={'model':model,'messages':[{'role':'user','content':
          f'Benchmark trial {trial}. Write a detailed technical explanation of how operating systems '
          'use demand paging, read-ahead, file-backed memory and page-cache reclamation. '
          'Use at least 500 words. Start directly with the explanation.'}],
          'temperature':0,'max_tokens':tokens,'chat_template_kwargs':{'enable_thinking':False}}
    if name=='gpt_oss_npu':
        body.pop('chat_template_kwargs',None)
        body['reasoning_effort']='low'
    start=time.monotonic()
    request=urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers)
    with urllib.request.urlopen(request,timeout=600) as response:data=json.load(response)
    elapsed=time.monotonic()-start
    count=data['usage']['completion_tokens']
    assert count>0
    return {'endpoint':name,'wall_seconds':elapsed,'completion_tokens':count,
            'wall_tokens_per_second':count/elapsed,'usage':data['usage'],
            'runtime_timings':data.get('timings'),'finish_reason':data['choices'][0]['finish_reason']}


result={'scope':('Three-processor experiment; Qwen4 not included; NPU activity inferred from dedicated FLM backend, no NPU utilization percentage' if args.include_npu else 'Two-family experiment only; Qwen4 and GPT-OSS not included'),
        'target_output_tokens':256,'trials':[]}
thread=threading.Thread(target=monitor);thread.start()
try:
    for name in endpoints:inference(name,'warmup',32)
    for trial in range(2):
        order=list(endpoints)
        if trial%2:order.reverse()
        start=time.monotonic()
        sequential=[inference(name,f'sequential-{trial}') for name in order]
        sequential_time=time.monotonic()-start
        start=time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
            concurrent_results=list(pool.map(lambda name:inference(name,f'concurrent-{trial}'),order))
        concurrent_time=time.monotonic()-start
        result['trials'].append({'sequential_seconds':sequential_time,
            'concurrent_seconds':concurrent_time,'pair_speedup':sequential_time/concurrent_time,
            'sequential':sequential,'concurrent':concurrent_results})
finally:
    stop.set();thread.join()
    result['minimum_available_memory_bytes']=min(x['memory_available_bytes'] for x in samples)
    result['maximum_gpu_busy_percent']=max((n for x in samples for n in x['gpu_busy_percent']),default=None)
    result['cpu_process_pid']=cpu_pid
    result['maximum_cpu_process_percent']=max(x['cpu_process_percent'] for x in samples)
    result['headroom_passed']=result['minimum_available_memory_bytes']>=20_000_000_000
    path=ROOT / ('.oracle/benchmarks/council-three.json' if args.include_npu else '.oracle/benchmarks/council-pair.json')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
if not result['headroom_passed']:raise SystemExit(1)

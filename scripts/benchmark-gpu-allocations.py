#!/usr/bin/env python3
"""Bounded real HIP allocations; preserve operational RAM during every case."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json, inventory

stop=threading.Event();samples=[]
def monitor():
    while not stop.is_set():
        value=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
        samples.append(value);stop.wait(0.05)

result={'configuration':'Current BIOS and kernel settings; no tuning applied',
        'ram_headroom_bytes':20_000_000_000,'cases':[],'passed':True}
thread=threading.Thread(target=monitor);thread.start()
try:
    for kind in ['device','host','managed']:
        for gib in [1,4,8]:
            size=gib*1024**3
            before=inventory()
            if before['memory']['MemAvailable']<size+20_536_870_912:
                result['cases'].append({'kind':kind,'bytes':size,'status':'not_attempted',
                                        'reason':'20GB headroom plus transient margin would be violated'})
                continue
            run=subprocess.run([str(ROOT/'.oracle/hip-allocation'),kind,str(size)],capture_output=True,text=True,timeout=60)
            if run.returncode:
                result['cases'].append({'kind':kind,'bytes':size,'status':'failed','returncode':run.returncode,'error':run.stderr.strip()})
                result['passed']=False
                break
            data=json.loads(run.stdout);data['status']='passed'
            data['memory_before']=before['memory']
            data['gpu_before']=before['gpus']
            data['memory_after_free']=inventory()['memory']
            result['cases'].append(data)
        if not result['passed']:break
finally:
    stop.set();thread.join()
    result['minimum_available_memory_bytes']=min(samples)
    if result['minimum_available_memory_bytes']<20_000_000_000:result['passed']=False
    atomic_json(ROOT/'.oracle/benchmarks/hip-allocations.json',result)
print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)

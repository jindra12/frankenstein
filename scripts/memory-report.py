#!/usr/bin/env python3
"""Read-only unified-memory report; does not change firmware or boot settings."""
import json
from pathlib import Path
import os
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'oracle'))
from control import atomic_json, inventory, read

report=inventory()
page=os.sysconf('SC_PAGE_SIZE')
report['page_size']=page
report['ttm']={}
for name in ['pages_limit','page_pool_size','dma32_pages_limit']:
    value=read('/sys/module/ttm/parameters/'+name)
    report['ttm'][name]={'pages':int(value),'bytes':int(value)*page} if value is not None else None
report['amdgpu_gttsize_MiB']=read('/sys/module/amdgpu/parameters/gttsize')
report['bios']={key:read('/sys/class/dmi/id/'+key) for key in ['bios_vendor','bios_version','bios_date']}
report['boot_parameters']=read('/proc/cmdline')
report['configuration_changed']=False
atomic_json(ROOT/'.oracle/benchmarks/unified-memory-baseline.json',report)
print(json.dumps({key:report[key] for key in ['memory','gpus','ttm','bios','amdgpu_gttsize_MiB','configuration_changed']},indent=2))

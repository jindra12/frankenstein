#!/usr/bin/env python3
"""Run actual HIP matrix operations; no model or inference app is implemented."""
import json
from pathlib import Path
import time
import torch
root=Path(__file__).resolve().parents[1]
assert torch.cuda.is_available() and torch.version.hip
properties=torch.cuda.get_device_properties(0)
assert 'gfx1151' in properties.gcnArchName,properties
results={}
for dtype in [torch.float32,torch.float16,torch.bfloat16]:
    start=time.monotonic()
    a=torch.ones((1024,1024),device='cuda',dtype=dtype)
    b=a@a
    torch.cuda.synchronize()
    assert bool(torch.all(b==1024).item()),dtype
    results[str(dtype)]={'passed':True,'seconds':time.monotonic()-start}
    del a,b
report={'passed':True,'torch':torch.__version__,'hip':torch.version.hip,'device':properties.name,'architecture':properties.gcnArchName,'device_total_memory_bytes':properties.total_memory,'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'tests':results,'scope':'Actual HIP float32/float16/BF16 GEMM; not model generation or maximum unified allocation capacity'}
(root/'.oracle/benchmarks/torch-rocm.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))

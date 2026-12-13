#!/usr/bin/env python3
"""Keep client context selections while sending only the canonical Qwen route ID."""
import datetime
import json
import os
from pathlib import Path
import shutil

os.umask(0o077)
root=Path(__file__).resolve().parents[1]
backup=root/'.oracle/backups/qwen-client-mapping'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
selected=json.loads((root/'.oracle/registry/qwen4-runtime.json').read_text())
pinned=json.loads((root/'config/qwen4.lock.json').read_text())
assert selected['id']==pinned['id'], 'Qwen client mapping must follow the pinned checkpoint lock'
for index,path in enumerate([Path.home()/'.config/opencode/opencode.json',root/'.oracle/opencode/config/opencode/opencode.json']):
    if not path.exists():continue
    data=json.loads(path.read_text());before=json.dumps(data,sort_keys=True)
    models=data.get('providers',{}).get('oracle',{}).get('models',{})
    for key in ['qwen4','qwen4-deep','qwen-256k']:
        if key in models:
            models[key]['modelID']='qwen4'
            context=models[key].get('limit',{}).get('context',65536)
            models[key]['name']=f'Qwen {context//1024}K'
    if json.dumps(data,sort_keys=True)!=before:
        backup.mkdir(parents=True,mode=0o700,exist_ok=True);shutil.copy2(path,backup/f'{index}-opencode.json')
        temporary=path.with_suffix('.json.qwen');temporary.write_text(json.dumps(data,indent=2)+'\n');temporary.replace(path)
print('Existing Qwen context selections now send modelID=qwen4; no backend aliases or authentication changes.')

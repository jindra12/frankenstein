#!/usr/bin/env python3
"""Read-only verification of upstream-converted and native-exported histories."""
import hashlib
import json
from pathlib import Path
import sys

source=Path(sys.argv[1]);export=Path(sys.argv[2]);target=Path(sys.argv[3])
raw=source.read_bytes();messages=[];environment_records=0
for line in raw.decode().splitlines():
    row=json.loads(line);p=row.get('payload',{})
    if row.get('type')=='response_item' and p.get('type')=='message' and p.get('role') in ['user','assistant'] and p.get('channel') not in ['analysis','summary']:
        text='\n'.join(c['text'] for c in p.get('content',[]) if c.get('type') in ['input_text','output_text','text'] and isinstance(c.get('text'),str))
        if text.strip().startswith('<environment_context>') and text.strip().endswith('</environment_context>'):
            environment_records+=1
        elif text:messages.append(text)
data=json.loads(export.read_text());strings=[]
def collect(value):
    if isinstance(value,str):strings.append(value)
    elif isinstance(value,list):
        for item in value:collect(item)
    elif isinstance(value,dict):
        for item in value.values():collect(item)
collect(data['messages'])
missing=[i for i,text in enumerate(messages) if not any(text in candidate for candidate in strings)]
report={'passed':not missing,'source_sha256':hashlib.sha256(raw).hexdigest(),'session_id':data['info']['id'],
        'visible_source_messages':len(messages),'harness_environment_records':environment_records,'missing_visible_message_indices':missing,'native_export_messages':len(data['messages']),
        'scope':'Exact visible-text preservation in official OpenCode export; provider internals and native tool replay are not certified'}
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
raise SystemExit(0 if report['passed'] else 1)

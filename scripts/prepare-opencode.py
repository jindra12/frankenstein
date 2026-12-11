#!/usr/bin/env python3
"""Prepare official OpenCode configuration and persistent local credentials."""
import json
import os
from pathlib import Path
import secrets

os.umask(0o077)
root=Path(__file__).resolve().parents[1]
state=root/'.oracle/opencode'
for directory in ['data','config/opencode','cache']:(state/directory).mkdir(parents=True,exist_ok=True)
secret=root/'.oracle/secrets/opencode-password'
if not secret.exists():secret.write_text(secrets.token_urlsafe(32)+'\n')
limits={'inkling':65536,'qwen4':65536,'inkling-deep':524288,'qwen4-deep':524288,'minicpm5':524288}
display_names={'inkling':'Inkling 64K','qwen4':'Qwen 64K','inkling-deep':'Inkling 512K','qwen4-deep':'Qwen 512K','minicpm5':'MiniCPM5 CPU 512K'}
config={'$schema':'https://opencode.ai/config.json','model':'oracle/qwen4','small_model':'oracle/qwen4','update':'disable','share':'disabled',
 'policies':[{'action':'provider.use','resource':'*','effect':'deny'},{'action':'provider.use','resource':'oracle','effect':'allow'}],
 'permissions':[{'action':'shell','resource':'*','effect':'ask'},{'action':'edit','resource':'*','effect':'ask'},{'action':'read','resource':str(root/'.oracle/secrets')+'/**','effect':'deny'}],
 'watcher':{'ignore':['.oracle/**']},
 'providers':{'oracle':{'name':'Oracle local models','package':'@opencode/ai/providers/openai-compatible',
 'settings':{'baseURL':'http://127.0.0.1:10110/v1','apiKey':'{file:'+str(root/'.oracle/secrets/oracle-api-key')+'}','encoding':'none','headerTimeout':900000,'chunkTimeout':900000},
 'models':{name:{'name':display_names.get(name,name),'modelID':'qwen4' if name.startswith('qwen') else ('inkling' if name.startswith('inkling') else name),'limit':{'context':context,'output':8192}} for name,context in limits.items()}}}}
(state/'config/opencode/opencode.json').write_text(json.dumps(config,indent=2)+'\n')
print('Official OpenCode configured for local models; sessions, cache and credentials persist privately.')

#!/usr/bin/env bash
# Configure the official CLI on this server; inference remains on loopback.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(opencode --version) == 'opencode v2.5.1' ]] || { echo 'Expected official OpenCode 2.5.1.' >&2; exit 3; }
python3 - "$ROOT" <<'PY'
import datetime,json,os,shutil,sys
from pathlib import Path
os.umask(0o077)
root=Path(sys.argv[1]); target=Path.home()/'.config/opencode/opencode.json'
target.parent.mkdir(parents=True,exist_ok=True)
data=json.loads(target.read_text()) if target.exists() else {}
limits={'qwen4':65536,'inkling':65536,'qwen4-deep':524288,'inkling-deep':524288,'qwen-256k':262144,'inkling-256k':262144}
names={'qwen4':'Qwen 64K','inkling':'Inkling 64K','qwen4-deep':'Qwen 512K','inkling-deep':'Inkling 512K','qwen-256k':'Qwen 256K','inkling-256k':'Inkling 256K'}
provider={'name':'Oracle on this server','package':'@opencode/ai/providers/openai-compatible',
 'settings':{'baseURL':'http://127.0.0.1:10110/v1','apiKey':'local','encoding':'none','headerTimeout':900000,'chunkTimeout':900000},
 'models':{n:{'name':names[n],'modelID':'qwen4' if n.startswith('qwen') else 'inkling','limit':{'context':v,'output':8192}} for n,v in limits.items()}}
data.update({'$schema':'https://opencode.ai/config.json','model':'oracle/qwen4','small_model':'oracle/qwen4','share':'disabled','update':'disable'})
data.setdefault('providers',{})['oracle']=provider
ignore=data.setdefault('watcher',{}).setdefault('ignore',[])
if '.oracle/**' not in ignore:ignore.append('.oracle/**')
content=json.dumps(data,indent=2)+'\n'
if target.exists() and target.read_text()!=content:
 backup=root/'.oracle/backups/opencode-local'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
 backup.mkdir(parents=True,exist_ok=True);shutil.copy2(target,backup/'opencode.json')
if not target.exists() or target.read_text()!=content:
 temporary=target.with_suffix('.json.tmp');temporary.write_text(content);temporary.replace(target)
print('Local OpenCode configured: pinned Qwen checkpoint and original Inkling, through 127.0.0.1:10110.')
PY

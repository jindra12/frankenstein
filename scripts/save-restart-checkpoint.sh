#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import datetime,hashlib,json,os,pathlib,shutil,sqlite3,sys
os.umask(0o077)
root=pathlib.Path(sys.argv[1]);state=root/'.oracle';stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
destination=state/'backups'/('pre-reboot-'+stamp);destination.mkdir(parents=True,mode=0o700)
for name in ['secrets','registry','checkpoints','contexts','webui-data/uploads']:
    source=state/name
    if source.is_dir():shutil.copytree(source,destination/name,symlinks=True)
for name in ['llama-swap.json','hermes/config.yaml','hermes/.env']:
    source=state/name
    if source.is_file():
        target=destination/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
databases=[state/'webui-data/webui.db',state/'webui-data/vector_db/chroma.sqlite3',state/'opencode/data/opencode/opencode.db',state/'state/llama-swap.sqlite',*list((state/'hermes').glob('*.db')),state/'hermes/cron/executions.db']
for source in databases:
    if not source.is_file():continue
    target=destination/source.relative_to(state);target.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(source.as_uri()+'?mode=ro',uri=True,timeout=30) as live,sqlite3.connect(target) as backup:
        live.backup(backup)
        assert backup.execute('PRAGMA quick_check').fetchone()[0]=='ok',source
manifest=[]
for path in destination.rglob('*'):
    if path.is_file() and not path.is_symlink():
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        manifest.append({'file':str(path.relative_to(destination)),'bytes':path.stat().st_size,'sha256':digest})
(destination/'manifest.json').write_text(json.dumps({'created_utc':stamp,'files':manifest},indent=2)+'\n')
(state/'backups/PRE-REBOOT-LATEST').write_text(str(destination)+'\n')
print('Private configuration, histories and SQLite backups verified: '+str(destination))
PY
sync

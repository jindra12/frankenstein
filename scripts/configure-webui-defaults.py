#!/usr/bin/env python3
"""Set supported WebUI defaults for local chat, preserving prior configuration."""
import json
import os
from pathlib import Path
import sqlite3
import time
root=Path(__file__).resolve().parents[1];os.umask(0o077)
p=root/'.oracle/webui-data/webui.db'
if not p.exists():raise SystemExit(0)
c=sqlite3.connect(p,timeout=30)
row=c.execute('select value,updated_at from config where key=?',('models.default_metadata',)).fetchone()
metadata=json.loads(row[0]) if row else {}
backup=root/'.oracle/backups/webui-default-model-metadata.json';backup.parent.mkdir(parents=True,exist_ok=True)
if not backup.exists():backup.write_text(json.dumps({'models.default_metadata':row},indent=2)+'\n')
# These are upstream builtinTools categories. Owner administration through
# Workspace remains available; assistants do not author server tools/models.
metadata.setdefault('builtinTools',{}).update(models=False,tools=False)
with c:c.execute('insert into config(key,value,updated_at) values(?,?,?) on conflict(key) do update set value=excluded.value,updated_at=excluded.updated_at',('models.default_metadata',json.dumps(metadata),int(time.time())))
print('WebUI assistant model/tool authoring disabled by default; owner Workspace controls retained.')

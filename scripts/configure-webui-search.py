#!/usr/bin/env python3
"""Enable WebUI's supported SearXNG connection; preserve prior values."""
import json
import os
from pathlib import Path
import sqlite3
import time
root=Path(__file__).resolve().parents[1];os.umask(0o077)
p=root/'.oracle/webui-data/webui.db'
if not p.exists():raise SystemExit(0)
c=sqlite3.connect(p,timeout=30)
settings={'web.search.enable':True,'web.search.engine':'searxng','web.search.searxng_query_url':'http://127.0.0.1:8888/search?q=<query>&format=json'}
backup=root/'.oracle/backups/webui-search-config.json';backup.parent.mkdir(parents=True,exist_ok=True)
if not backup.exists():backup.write_text(json.dumps({key:c.execute('select value,updated_at from config where key=?',(key,)).fetchone() for key in settings},indent=2)+'\n')
with c:
    for key,value in settings.items():c.execute('insert into config(key,value,updated_at) values(?,?,?) on conflict(key) do update set value=excluded.value,updated_at=excluded.updated_at',(key,json.dumps(value),int(time.time())))
print('WebUI standard SearXNG connection enabled; previous configuration backed up.')

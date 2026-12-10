#!/usr/bin/env python3
"""Migrate only Oracle's local embedding concurrency; preserve other settings."""
import json
import os
from pathlib import Path
import sqlite3
import time

os.umask(0o077)
root=Path(__file__).resolve().parents[1]
database=root/'.oracle/webui-data/webui.db'
if not database.exists():raise SystemExit(0)
assert not database.is_symlink()
connection=sqlite3.connect(database,timeout=30)
if not connection.execute("select 1 from sqlite_master where type='table' and name='config'").fetchone():raise SystemExit(0)
values=dict(connection.execute('select key,value from config where key in (?,?)',('rag.embedding_model','rag.embedding_engine')))
def decode(value):
    try:return json.loads(value)
    except (ValueError,TypeError):return value
if decode(values.get('rag.embedding_model'))!='oracle-embedding' or decode(values.get('rag.embedding_engine'))!='openai':raise SystemExit(0)
settings={'rag.embedding_concurrent_requests':2,'rag.embedding_batch_size':1}
backup=root/'.oracle/backups/webui-embedding-config.json';backup.parent.mkdir(parents=True,exist_ok=True)
if not backup.exists():
    old={key:connection.execute('select value,updated_at from config where key=?',(key,)).fetchone() for key in settings}
    backup.write_text(json.dumps(old,indent=2)+'\n')
with connection:
    for key,value in settings.items():
        connection.execute('insert into config(key,value,updated_at) values(?,?,?) on conflict(key) do update set value=excluded.value,updated_at=excluded.updated_at',(key,json.dumps(value),int(time.time())))
connection.close()
print('Oracle embedding configuration: batch 1, concurrency 2; prior values backed up.')

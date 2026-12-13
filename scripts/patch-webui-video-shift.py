#!/usr/bin/env python3
"""Patch the WebUI Wan2.2 video connection in place: insert ModelSamplingSD3
(shift 5.0) between UNETLoader and KSampler, default length 49 frames (~2s @24fps).

Idempotent. Backs up the prior videos.connections to .oracle/backups/.
Root cause: without ModelSamplingSD3 the TI2V-5B sampler runs at the wrong
sigma shift and produces near-static clips (verified 2026-12-13: static ball
vs. clear vertical bounce with shift=5).
"""
import json
import sqlite3
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
db_path = root / '.oracle/webui-data/webui.db'
backup = root / '.oracle/backups/webui-videos-connections-prefix.json'

conn = sqlite3.connect(db_path, timeout=30)
cur = conn.cursor()
row = cur.execute("SELECT value FROM config WHERE key='videos.connections'").fetchone()
conns = json.loads(row[0])
if not backup.exists():
    backup.write_text(row[0] + '\n')

changed = False
for c in conns:
    wf = json.loads(c['config']['workflow'])
    if '1b' not in wf:
        wf['1b'] = {'inputs': {'shift': 5.0, 'model': ['1', 0]}, 'class_type': 'ModelSamplingSD3',
                    '_meta': {'title': 'Sigma Shift'}}
        changed = True
    if wf['7']['inputs'].get('model') != ['1b', 0]:
        wf['7']['inputs']['model'] = ['1b', 0]
        changed = True
    if wf['6']['inputs'].get('length') != 49:
        wf['6']['inputs']['length'] = 49
        changed = True
    c['config']['workflow'] = json.dumps(wf)
    # length node mapping stays on node 6; add shift mapping so chats can override.
    nodes = c['config'].get('nodes') or []
    if not any(n.get('type') == 'shift' for n in nodes):
        nodes.append({'type': 'shift', 'key': 'shift', 'node_ids': ['1b']})
        changed = True
    c['config']['nodes'] = nodes

if changed:
    now = int(time.time() * 1000)
    with conn:
        cur.execute("UPDATE config SET value=?, updated_at=? WHERE key='videos.connections'",
                    (json.dumps(conns), now))
print('patched:', changed)
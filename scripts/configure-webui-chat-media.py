#!/usr/bin/env python3
"""Enable chat-level media capabilities in Open WebUI (idempotent).

1. models.default_metadata: add image_generation + video_generation to
   defaultFeatureIds so chats get the native generate_image/generate_video
   tools; attach the oracle_models custom tool by id.
2. user.permissions.features.video_generation = true (owner account).
3. Update the oracle_models tool source from config/webui-tools/oracle_models.py
   through the supported admin API so caches/files stay in sync.

Backs up prior state to .oracle/backups/webui-chat-media-features.json.
Direct DB writes for config keys follow the configure-webui-media.py precedent;
tool updates go through /api/v1/tools/id/{id}/update.
"""
import json
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import owner_token, request  # noqa: E402

DB = root / '.oracle/webui-data/webui.db'
BACKUP = root / '.oracle/backups/webui-chat-media-features.json'
TOOL_SOURCE = root / 'config/webui-tools/oracle_models.py'

import sqlite3  # noqa: E402

conn = sqlite3.connect(DB, timeout=30)
cursor = conn.cursor()
now_ms = int(time.time() * 1000)

# --- Backup -------------------------------------------------------------
backup = {}
for key in ('models.default_metadata', 'user.permissions'):
    row = cursor.execute('SELECT value FROM config WHERE key=?', (key,)).fetchone()
    backup[key] = json.loads(row[0]) if row else None
BACKUP.parent.mkdir(parents=True, exist_ok=True)
if not BACKUP.exists():
    BACKUP.write_text(json.dumps(backup, indent=2) + '\n')

# --- 1. Model default metadata: features + oracle_models tool ------------
meta = json.loads(cursor.execute(
    "SELECT value FROM config WHERE key='models.default_metadata'").fetchone()[0])
features = meta.setdefault('defaultFeatureIds', [])
for feature in ('image_generation', 'video_generation'):
    if feature not in features:
        features.append(feature)
tool_ids = meta.setdefault('toolIds', [])
if 'oracle_models' not in tool_ids:
    tool_ids.append('oracle_models')

# --- 2. Owner video generation permission --------------------------------
perms = json.loads(cursor.execute(
    "SELECT value FROM config WHERE key='user.permissions'").fetchone()[0])
perms.setdefault('features', {})['video_generation'] = True

with conn:
    for key, value in (('models.default_metadata', json.dumps(meta)),
                       ('user.permissions', json.dumps(perms))):
        cursor.execute('''
            INSERT INTO config(key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at
        ''', (key, value, now_ms))
conn.close()

# --- 3. oracle_models tool source via API ---------------------------------
content = TOOL_SOURCE.read_text()
result = request(root, '/api/v1/tools/', )
tools = result if isinstance(result, list) else result.get('items') or result.get('tools') or []
existing = next((t for t in tools if (t.get('id') == 'oracle_models')), None)
if existing is None:
    raise SystemExit('oracle_models tool not found; install it first')
meta_out = existing.get('meta') or {}
updated = request(root, '/api/v1/tools/id/oracle_models/update', {
    'id': 'oracle_models',
    'name': existing.get('name', 'Oracle Models'),
    'content': content,
    'meta': meta_out,
})
print('oracle_models tool updated:', bool(updated))
print('defaultFeatureIds:', features)
print('toolIds:', tool_ids)
print('video_generation permission: true')
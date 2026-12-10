#!/usr/bin/env python3
"""Enable maintained native WebUI capabilities through its supported settings API."""
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request

os.umask(0o077)
settings = request(root, '/api/v1/configs/models')
backup = root / '.oracle/backups/webui-native-tools-model-defaults.json'
backup.parent.mkdir(parents=True, exist_ok=True)
if not backup.exists():
    backup.write_text(json.dumps(settings, indent=2) + '\n')
meta = settings.get('DEFAULT_MODEL_METADATA') or {}
capabilities = meta.setdefault('capabilities', {})
capabilities.update(builtin_tools=True, web_search=True, file_upload=True)
builtins = meta.setdefault('builtinTools', {})
builtins.update(time=True, web_search=True, files=True, knowledge=True,
                chats=True, notes=True, skills=True, todos=True, user_input=True,
                visualizations=True)
# Preserve the explicit prohibition on assistant-authored models and server code.
builtins.update(models=False, tools=False)
features = meta.setdefault('defaultFeatureIds', [])
if 'web_search' not in features:
    features.append('web_search')
params = settings.get('DEFAULT_MODEL_PARAMS') or {}
params['function_calling'] = 'native'
settings.update(DEFAULT_MODEL_METADATA=meta, DEFAULT_MODEL_PARAMS=params)
updated = request(root, '/api/v1/configs/models', settings)
assert updated['DEFAULT_MODEL_METADATA']['builtinTools']['time'] is True
assert 'web_search' in updated['DEFAULT_MODEL_METADATA']['defaultFeatureIds']
assert updated['DEFAULT_MODEL_PARAMS']['function_calling'] == 'native'
print('Native WebUI time, web search/URL fetch, files, knowledge, history, notes, skills and task-list categories configured. New chats default to web search; actual execution verification follows.')

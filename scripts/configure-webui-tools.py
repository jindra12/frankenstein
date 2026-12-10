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
user_settings = request(root, '/api/v1/users/user/settings') or {}
user_backup = root / '.oracle/backups/webui-owner-settings-before-always-tools.json'
if not user_backup.exists():
    user_backup.write_text(json.dumps(user_settings, indent=2) + '\n')
ui = user_settings.setdefault('ui', {}) or {}
ui['webSearch'] = 'always'
user_settings['ui'] = ui
saved = request(root, '/api/v1/users/user/settings/update', user_settings)
assert saved['ui']['webSearch'] == 'always'
chat_settings = request(root, '/api/v1/chats/config')
chat_backup = root / '.oracle/backups/webui-chat-config-before-visible-tools.json'
if not chat_backup.exists():
    chat_backup.write_text(json.dumps(chat_settings, indent=2) + '\n')
# Keep essential web/time tools directly visible while retaining native discovery
# for larger schemas, to avoid adding every tool definition to every prompt.
chat_settings['TOOL_SEARCH_DEFER_BUILTIN_TOOLS'] = True
always = chat_settings.get('TOOL_SEARCH_ALWAYS_LOADED') or []
chat_settings['TOOL_SEARCH_ALWAYS_LOADED'] = sorted(set(always) | {
    'search_web', 'fetch_url', 'get_current_timestamp', 'view_skill', 'oracle-git_git_status'})
request(root, '/api/v1/chats/config', chat_settings)
print('Native WebUI time, web search/URL fetch, files, knowledge, history, notes, skills and task-list categories configured. New chats default to web search; actual execution verification follows.')
print('Owner web search set to Always, including existing chats; web/time/skill tools always visible, remaining tools available through native discovery. Refresh browser once to load account settings.')

#!/usr/bin/env python3
"""Register the official confined Git MCP through WebUI's native connector API."""
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request

connection = {
    'type': 'mcp', 'url': 'http://127.0.0.1:10130/mcp', 'path': '',
    'auth_type': 'none', 'key': '',
    'config': {'enable': True, 'function_name_filter_list':
               'git_status,git_diff_unstaged,git_diff_staged'},
    'info': {'id': 'oracle-git', 'name': 'Oracle Git',
             'description': 'Read-only Git inspection of /home/jan/frankenstein on the Oracle server. Does not access client-device repositories.'},
}
verified = request(root, '/api/v1/configs/connectors/verify', connection)
assert verified.get('status') is True, verified
settings = request(root, '/api/v1/configs/connectors')
backup = root / '.oracle/backups/webui-connectors-before-git.json'
backup.parent.mkdir(parents=True, exist_ok=True)
if not backup.exists():
    backup.write_text(json.dumps(settings, indent=2) + '\n')
others = [c for c in settings['TOOL_SERVER_CONNECTIONS'] if (c.get('info') or {}).get('id') != 'oracle-git']
request(root, '/api/v1/configs/connectors', {'TOOL_SERVER_CONNECTIONS': others + [connection]})
models = request(root, '/api/v1/configs/models')
meta = models.setdefault('DEFAULT_MODEL_METADATA', {}) or {}
ids = meta.setdefault('toolIds', [])
if 'server:mcp:oracle-git' not in ids:
    ids.append('server:mcp:oracle-git')
models['DEFAULT_MODEL_METADATA'] = meta
request(root, '/api/v1/configs/models', models)
specs = request(root, '/api/v1/tools/id/server:mcp:oracle-git/specs')
(root / '.oracle/webui-git-specs.json').write_text(json.dumps(specs, indent=2) + '\n')
print('Native Git MCP connector verified and enabled for new chats; write tools filtered out.')

#!/usr/bin/env python3
"""Configure the official browser MCP through supported WebUI connector APIs."""
import json
from pathlib import Path
import sys
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request

connection = {
    'type': 'mcp', 'url': 'http://127.0.0.1:10131/mcp', 'path': '',
    'auth_type': 'none', 'key': '',
    'config': {'enable': True, 'function_name_filter_list':
               'browser_navigate,browser_snapshot,browser_wait_for,browser_take_screenshot,browser_navigate_back,browser_tabs,browser_close,browser_console_messages,browser_network_requests'},
    'info': {'id': 'oracle-browser', 'name': 'Oracle Browser',
             'description': 'Sandboxed Playwright browser for JavaScript/SPA pages, snapshots and screenshots. Separate anonymous automation profile; no personal browser sessions.'},
}
for attempt in range(20):
    try:
        checked = request(root, '/api/v1/configs/connectors/verify', connection)
        assert checked.get('status') is True, checked
        break
    except Exception:
        if attempt == 19:
            raise
        time.sleep(1)
settings = request(root, '/api/v1/configs/connectors')
backup = root / '.oracle/backups/webui-connectors-before-playwright.json'
backup.parent.mkdir(parents=True, exist_ok=True)
if not backup.exists():
    backup.write_text(json.dumps(settings, indent=2) + '\n')
others = [c for c in settings['TOOL_SERVER_CONNECTIONS'] if (c.get('info') or {}).get('id') != 'oracle-browser']
request(root, '/api/v1/configs/connectors', {'TOOL_SERVER_CONNECTIONS': others + [connection]})
models = request(root, '/api/v1/configs/models')
meta = models.get('DEFAULT_MODEL_METADATA') or {}
ids = meta.setdefault('toolIds', [])
if 'server:mcp:oracle-browser' not in ids:
    ids.append('server:mcp:oracle-browser')
models['DEFAULT_MODEL_METADATA'] = meta
request(root, '/api/v1/configs/models', models)
specs = request(root, '/api/v1/tools/id/server:mcp:oracle-browser/specs')['specs']
names = {s['name'] for s in specs}
assert {'browser_navigate', 'browser_snapshot', 'browser_wait_for'} <= names
assert not names & {'browser_run_code', 'browser_evaluate', 'browser_file_upload', 'browser_fill_form', 'browser_click'}
print('Native Oracle Browser connector configured for page reading and snapshots; arbitrary code, file upload and form actions excluded.')

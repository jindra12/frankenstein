#!/usr/bin/env python3
"""Exercise native WebUI tool discovery/execution through its real chat/socket APIs."""
import argparse
import json
from pathlib import Path
import sys
import threading
import time
import uuid

import socketio

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import owner_token, request

parser = argparse.ArgumentParser()
parser.add_argument('--model', default='qwen4')
parser.add_argument('--case', choices=['time', 'fetch', 'search', 'git', 'skill', 'all'], default='all')
parser.add_argument('--timeout', type=int, default=600)
args = parser.parse_args()
cases = {
    'time': ('get_current_timestamp', 'Use get_current_timestamp to obtain the current time. Then report its current_iso value. Do not guess the time.'),
    'fetch': ('fetch_url', 'Use fetch_url to read https://example.com/ and tell me the page title. Fetch the page before answering.'),
    'search': ('search_web', 'Use search_web to find the official Open WebUI GitHub repository. Give its URL with a source citation.'),
    'git': ('git_status', 'Use the Oracle Git integration to inspect git_status of /home/jan/frankenstein. Tell me whether this server repository has uncommitted changes. Do not modify files.'),
    'skill': ('view_skill', 'Read the oracle-complete-document skill using view_skill and explain its rule for checking whether an uploaded chapter ends mid-sentence.'),
}
report = {'model': args.model, 'cases': [], 'passed': False}
path = root / '.oracle/benchmarks' / ('webui-tools-' + args.model + '.json')
client = socketio.Client(reconnection=False, logger=False, engineio_logger=False)
lock = threading.Lock()
finished = threading.Event()
active_chat = None
events = []


@client.on('events')
def receive(event):
    if event.get('chat_id') != active_chat:
        return
    payload = event.get('data') or {}
    with lock:
        events.append(payload)
    data = payload.get('data') or {}
    if payload.get('type') == 'chat:completion' and (data.get('done') or data.get('error')):
        finished.set()
    if payload.get('type') == 'chat:active' and data.get('active') is False:
        finished.set()


try:
    client.connect('http://127.0.0.1:3000', socketio_path='ws/socket.io',
                   auth={'token': owner_token(root)}, transports=['websocket'])
    sid = client.get_sid('/')
    for label, (expected, prompt) in cases.items():
        if args.case == 'all' and label in ('git', 'skill'):
            continue
        if args.case not in ('all', label):
            continue
        active_chat = 'temporary:' + sid + ':' + str(uuid.uuid4())
        finished.clear()
        with lock:
            events.clear()
        start = time.monotonic()
        response = request(root, '/api/chat/completions', {
            'model': args.model, 'messages': [{'role': 'user', 'content': prompt}],
            'stream': True, 'session_id': sid, 'chat_id': active_chat, 'id': str(uuid.uuid4()),
            'params': {'function_calling': 'native', 'temperature': 0, 'max_tokens': 512},
            'features': {'web_search': True}, 'background_tasks': {},
            **({'tool_ids': ['server:mcp:oracle-git']} if label == 'git' else {}),
        })
        assert response.get('status') is True, response
        assert finished.wait(args.timeout), 'Timed out waiting for native WebUI tool/chat completion'
        with lock:
            recorded = list(events)
        call_names = {}
        completed = set()
        outputs = {}
        errors = []
        for event in recorded:
            data = event.get('data') or {}
            if data.get('error'):
                errors.append(data['error'])
            for item in data.get('output') or []:
                if item.get('type') == 'function_call':
                    call_names[item.get('call_id') or item.get('id')] = item.get('name') or (item.get('function') or {}).get('name')
                elif item.get('type') == 'function_call_output':
                    if item.get('status') == 'completed':
                        completed.add(item.get('call_id'))
                        outputs[item.get('call_id')] = '\n'.join(part.get('text', '') for part in item.get('output') or [] if isinstance(part, dict))
        executed = sorted({call_names[c] for c in completed if call_names.get(c)})
        if label == 'git':
            matched = {name for name in call_names.values() if name.endswith('git_status')}
        else:
            matched = {expected}
        result_text = '\n'.join(outputs.get(c, '') for c in completed if call_names.get(c) in matched)
        if label == 'time':
            try:
                result_verified = abs(json.loads(result_text)['current_timestamp'] - time.time()) < 600
            except Exception:
                result_verified = False
        elif label == 'fetch':
            result_verified = 'example domain' in result_text.lower()
        elif label == 'search':
            result_verified = 'github.com/open-webui/open-webui' in result_text.lower()
        elif label == 'git':
            result_verified = 'repository status:' in result_text.lower()
        else:
            result_verified = 'pagination' in result_text.lower() and 'ending' in result_text.lower()
        item = {'case': label, 'expected_tool': expected, 'discovered_calls': sorted(set(call_names.values())),
                'executed_tools': executed, 'errors': errors, 'seconds': time.monotonic() - start,
                'tool_result_verified': result_verified,
                'passed': bool(set(executed) & matched) and result_verified and not errors}
        report['cases'].append(item)
        # Full synthetic test events stay private; they contain no owner's chat history.
        (root / '.oracle' / f'webui-{args.model}-{label}-events.json').write_text(json.dumps(recorded, indent=2) + '\n')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2) + '\n')
        assert item['passed'], item
    report['passed'] = True
except Exception as error:
    report['error'] = str(error)
finally:
    if client.connected:
        client.disconnect()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)

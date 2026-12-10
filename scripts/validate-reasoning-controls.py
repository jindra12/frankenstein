#!/usr/bin/env python3
"""Check supported reasoning controls through the maintained router."""
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

root = Path(__file__).resolve().parents[1]
report = {'passed': False, 'cases': []}
path = root / '.oracle/benchmarks/reasoning-controls.json'
controls = [
    ('effort-none', {'reasoning_effort': 'none'}, 200),
    ('effort-low', {'reasoning_effort': 'low'}, 200),
    ('template-disabled', {'chat_template_kwargs': {'enable_thinking': False}}, 200),
    ('invalid-double-control', {'reasoning_effort': 'none',
                                'chat_template_kwargs': {'enable_thinking': False}}, 400),
]
try:
    for model in ('qwen4', 'inkling-deep'):
        for label, settings, expected in controls:
            body = {'model': model, 'messages': [{'role': 'user', 'content': 'Reply with READY.'}],
                    'max_tokens': 32, 'temperature': 0, **settings}
            req = urllib.request.Request('http://127.0.0.1:10110/v1/chat/completions',
                                         data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
            start = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=600) as response:
                    status = response.status
                    data = json.load(response)
            except urllib.error.HTTPError as error:
                status = error.code
                data = json.loads(error.read())
            report['cases'].append({'model': model, 'control': label, 'status': status,
                                    'expected': expected, 'seconds': time.monotonic() - start})
            assert status == expected, data
            if status == 200:
                assert data.get('choices'), data
            else:
                assert 'conflicts' in data['error']['message'], data
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, indent=2) + '\n')
    report['passed'] = True
except Exception as error:
    report['error'] = str(error)
finally:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)

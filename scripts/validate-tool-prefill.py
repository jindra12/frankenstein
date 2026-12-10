#!/usr/bin/env python3
"""Exercise native prefill and cached tool-result continuations across row boundaries."""
import argparse
import json
import re
from pathlib import Path
import time
import urllib.error
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument('--model', default='qwen4')
parser.add_argument('--repeats', type=int, default=2500)
parser.add_argument('--base-url', default='http://127.0.0.1:10110/v1')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
report = {'model': args.model, 'cases': [], 'passed': False,
          'scope': 'Synthetic long prefill and tool-result continuations; not a full 512K test'}
path = root / '.oracle/benchmarks' / ('tool-prefill-' + re.sub(r'[^A-Za-z0-9._-]', '_', args.model) + '.json')
tools = [{'type': 'function', 'function': {'name': 'get_build_status',
          'description': 'Read build status', 'parameters': {'type': 'object', 'properties': {}}}}]
messages = [{'role': 'system', 'content': 'Use get_build_status when requested. After receiving its result, report BUILD_OK.'},
            {'role': 'user', 'content': ('alpha beta gamma delta epsilon zeta eta theta iota kappa.\n' * args.repeats)
             + '\nCall get_build_status to check the build.'}]

def request(label, **settings):
    memory = {line.split(':', 1)[0]: int(line.split()[1]) * 1024
              for line in Path('/proc/meminfo').read_text().splitlines()}
    assert memory['MemAvailable'] > 22_000_000_000, 'Insufficient live RAM headroom'
    body = {'model': args.model, 'messages': messages, 'temperature': 0,
            'max_tokens': 96, 'chat_template_kwargs': {'enable_thinking': False}, **settings}
    start = time.monotonic()
    req = urllib.request.Request(args.base_url.rstrip('/') + '/chat/completions',
                                 data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=600) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(error.read().decode()[:2000]) from error
    report['cases'].append({'label': label, 'seconds': time.monotonic() - start,
                            'usage': result.get('usage'), 'timings': result.get('timings')})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + '\n')
    return result['choices'][0]['message']

try:
    for words in (255, 511, 512, 513, 1024):
        assistant = request('tool-call-before-' + str(words), tools=tools,
                            tool_choice={'type': 'function', 'function': {'name': 'get_build_status'}})
        assert assistant.get('tool_calls'), 'Expected an actual native tool call'
        messages.append(assistant)
        for call in assistant['tool_calls']:
            messages.append({'role': 'tool', 'tool_call_id': call['id'],
                             'content': 'checked ' * words + '\nBUILD_OK'})
        assistant = request('tool-result-' + str(words))
        assert 'BUILD_OK' in (assistant.get('content') or ''), 'Tool result was not understood'
        messages.append(assistant)
        messages.append({'role': 'user', 'content': 'Check get_build_status again.'})
    report['passed'] = True
except Exception as error:
    report['error'] = str(error)
finally:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)

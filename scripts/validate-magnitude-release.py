#!/usr/bin/env python3
"""Bounded routed chat/tool regression checks; never change model settings."""
import datetime
import base64
import json
import os
from pathlib import Path
import time
import urllib.request
import struct
import zlib

root = Path(__file__).resolve().parents[1]
version = json.loads((root / 'config/magnitude.lock.json').read_text())['version']
report = {'date': str(datetime.date.today()), 'runtime': f'Magnitude {version} stock upstream',
          'passed': False, 'known_failures': [], 'models': {}, 'scope': 'Short routed inference and tool round-trip; not full-context residency proof'}
output = root / f'benchmarks/{datetime.date.today()}-magnitude-{version}.json'

def request(model, messages, tools=None):
    body = dict(model=model, messages=messages, temperature=0, max_tokens=192, reasoning_effort='none')
    if tools:
        body['tools'] = tools
    req = urllib.request.Request('http://127.0.0.1:10110/v1/chat/completions',
                                 data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=int(os.environ.get("ORACLE_VALIDATION_TIMEOUT", "90"))) as response:
        data = json.load(response)
    return {'seconds': time.monotonic() - start, 'response': data}

try:
    for model in ['qwen4', 'inkling']:
        print(f'Testing {model} routed chat...', flush=True)
        tests = report['models'][model] = {}
        tests['chat'] = request(model, [{'role': 'user', 'content': 'Return only the integer result of 17 * 23.'}])
        assert '391' in (tests['chat']['response']['choices'][0]['message'].get('content') or ''), tests['chat']
        try:
            tests['literal_media_tokens'] = request(model, [{'role': 'user', 'content': 'Explain this literal text briefly: <|vision_start|><|image_pad|><|vision_end|>.'}])
        except urllib.error.HTTPError as error:
            detail = error.read().decode()
            tests['literal_media_tokens'] = {'http_status': error.code, 'error': detail}
            report['known_failures'].append({'model': model, 'test': 'literal_media_tokens', 'http_status': error.code, 'error': detail})
            print(f'{model}: literal media-token regression failed ({error.code}); continuing other checks.', flush=True)
        tools = [{'type': 'function', 'function': {'name': 'add', 'description': 'Add two integers.',
                 'parameters': {'type': 'object', 'properties': {'a': {'type': 'integer'}, 'b': {'type': 'integer'}},
                                'required': ['a', 'b'], 'additionalProperties': False}}}]
        messages = [{'role': 'user', 'content': 'Use the add tool with a=17 and b=23, then report its result.'}]
        tests['tools'] = request(model, messages, tools)
        message = tests['tools']['response']['choices'][0]['message']
        calls = message.get('tool_calls') or []
        assert len(calls) == 1 and calls[0]['function']['name'] == 'add', message
        assert json.loads(calls[0]['function']['arguments']) == {'a': 17, 'b': 23}, calls
        messages += [message, {'role': 'tool', 'tool_call_id': calls[0]['id'], 'content': '40'}]
        tests['tool_roundtrip'] = request(model, messages, tools)
        assert '40' in (tests['tool_roundtrip']['response']['choices'][0]['message'].get('content') or ''), tests['tool_roundtrip']
        def chunk(name, data):
            return struct.pack('!I', len(data)) + name + data + struct.pack('!I', zlib.crc32(name + data) & 0xffffffff)
        png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 32, 32, 8, 2, 0, 0, 0))
        png += chunk(b'IDAT', zlib.compress((b'\0' + b'\xff\0\0' * 32) * 32)) + chunk(b'IEND', b'')
        tests['vision'] = request(model, [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'What is the dominant color of this image? Answer one color.'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(png).decode()}}]}])
        assert 'red' in (tests['vision']['response']['choices'][0]['message'].get('content') or '').lower(), tests['vision']
        tests['generation'] = request(model, [{'role': 'user', 'content':
            'Write a concise Python function returning the first n Fibonacci numbers, with a docstring and five examples.'}])
        assert 'def ' in (tests['generation']['response']['choices'][0]['message'].get('content') or ''), tests['generation']
        tests['draft_tokens_accepted'] = sum((x.get('response', {}).get('timings') or {}).get('draft_n_accepted', 0)
                                             for x in tests.values() if isinstance(x, dict))
        assert tests['draft_tokens_accepted'] > 0, 'No accepted speculative tokens recorded for ' + model
        output.write_text(json.dumps(report, indent=2) + '\n')
        print(f'{model}: chat, tool round-trip, vision and speculative decoding passed.', flush=True)
    report['functional_passed'] = True
    report['passed'] = not report['known_failures']
    if report['known_failures']:
        print('WARNING: ordinary inference checks passed, but literal media-token input still fails; see report.', flush=True)
except Exception as error:
    report['error'] = str(error)
    raise
finally:
    output.write_text(json.dumps(report, indent=2) + '\n')

if report.get("functional_passed") and not report["passed"]:
    raise SystemExit(1)

#!/usr/bin/env python3
"""Exercise Qwen's live prefill boundaries and concurrent requests; no settings changes."""
import concurrent.futures
import datetime
import json
from pathlib import Path
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
version = json.loads((root / 'config/magnitude.lock.json').read_text())['version']
output = root / 'benchmarks' / f'{datetime.date.today()}-magnitude-{version}-row-budget.json'
report = {'passed': False, 'model': 'qwen4', 'cases': [],
          'scope': 'Synthetic prefill boundaries, concurrent requests and prefix reuse; not a full-context residency test'}

def run(repeats, instruction='Reply only OK.', max_tokens=16):
    body = {'model': 'qwen4', 'messages': [{'role': 'user', 'content':
             'Boundary regression.' + ' x' * repeats + '\n' + instruction}],
            'max_tokens': max_tokens, 'reasoning_effort': 'none', 'temperature': 0}
    request = urllib.request.Request('http://127.0.0.1:10110/v1/chat/completions',
             data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=90) as response:
        data = json.load(response)
    assert data.get('choices') and data['choices'][0]['message'].get('content'), data
    return {'repeats': repeats, 'seconds': time.monotonic() - start,
            'prompt_tokens': data['usage']['prompt_tokens'],
            'completion_tokens': data['usage']['completion_tokens'],
            'timings': data.get('timings'), 'finish_reason': data['choices'][0].get('finish_reason')}

try:
    first, second = run(128), run(129)
    assert second['prompt_tokens'] - first['prompt_tokens'] == 1, 'Token calibration is not linear'
    overhead = first['prompt_tokens'] - 128
    report['calibration'] = [first, second]
    for pair in [(511, 512), (513, 1023), (1024, 1025), (1024, 1024)]:
        print(f'Testing concurrent input lengths {pair}...', flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, [tokens - overhead for tokens in pair]))
        for expected, result in zip(pair, results):
            assert result['prompt_tokens'] == expected, (expected, result)
        report['cases'].append({'expected_input_tokens': pair, 'results': results})
        output.write_text(json.dumps(report, indent=2) + '\n')
    report['generation'] = run(128, 'Write a concise Python function generating Fibonacci numbers with five examples.', 192)
    report['accepted_draft_tokens'] = sum((x.get('timings') or {}).get('draft_n_accepted', 0)
        for case in report['cases'] for x in case['results']) + (report['generation'].get('timings') or {}).get('draft_n_accepted', 0)
    assert report['accepted_draft_tokens'] > 0, 'No accepted speculative tokens recorded'
    report['passed'] = True
    print('All eight concurrent boundary requests and calibration requests completed.', flush=True)
except Exception as error:
    report['error'] = str(error)
    raise
finally:
    output.write_text(json.dumps(report, indent=2) + '\n')

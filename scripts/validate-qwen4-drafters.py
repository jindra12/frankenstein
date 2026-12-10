#!/usr/bin/env python3
"""Exercise native MTP and the pinned official DFlash2, restoring native MTP."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--model',choices=['qwen4','inkling'],default='qwen4')
args=parser.parse_args()
os.environ['XDG_RUNTIME_DIR'] = '/run/user/' + str(os.getuid())
os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=' + os.environ['XDG_RUNTIME_DIR'] + '/bus'
if args.model=='inkling':
    os.environ['MAGNITUDE_DEV_DATA_DIR']=str(root/'.oracle/magnitude-isolation/inkling')
    os.environ['MAGNITUDE_DEV_PORT']='10106'
registry = json.loads((root / '.oracle/registry' / (args.model+'-runtime.json')).read_text())
model = registry['runtime_model_id']
cli = str(Path.home() / '.magnitude/bin/magnitude')
output = root / '.oracle/benchmarks' / (args.model+'-drafters.json')
report = {'model': model, 'passed': False, 'modes': {}, 'default_restored': False}
port=10106 if args.model=='inkling' else 10100
default=registry['dflash2_file'] if args.model=='inkling' else 'built-in'
modes=([('dflash2',registry['dflash2_file']),('dspark',registry['dspark_file'])] if args.model=='inkling'
       else [('native-mtp','built-in'),('dflash2',registry['dflash2_file'])])


def choose(drafter):
    subprocess.run([cli, 'models', 'drafter', model, drafter, '--json'], check=True,
                   stdout=subprocess.DEVNULL)


try:
    for mode, drafter in modes:
        choose(drafter)
        status = json.loads(subprocess.check_output([cli, 'models', 'show', model, '--json']))['model']
        assert status['drafter']['verdict']['_tag'] == 'Bound', status['drafter']
        cases = []
        for label, prompt, limit in [
            ('arithmetic', 'Return only the integer result of 17 * 23.', 32),
            ('generation', 'Write a Python function that computes the first n Fibonacci numbers, followed by five small examples. Be concise.', 384),
        ]:
            start = time.monotonic()
            body = {'model': model, 'messages': [{'role': 'user', 'content': prompt}],
                    'reasoning_effort': 'none', 'temperature': 0,
                    'max_tokens': limit}
            req = urllib.request.Request(f'http://127.0.0.1:{port}/inference/v1/chat/completions',
                                         data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=900) as response:
                result = json.load(response)
            content = result['choices'][0]['message'].get('content') or ''
            assert ('391' in content) if label == 'arithmetic' else ('def ' in content), content
            cases.append({'case': label, 'seconds': time.monotonic() - start,
                          'usage': result.get('usage'), 'timings': result.get('timings'),
                          'correct_synthetic_output': True})
        proposed=sum((c.get('timings') or {}).get('draft_n',0) for c in cases)
        accepted=sum((c.get('timings') or {}).get('draft_n_accepted',0) for c in cases)
        report['modes'][mode] = {'bound_method': status['drafter']['verdict']['method'], 'cases': cases,
                               'draft_tokens_proposed':proposed,'draft_tokens_accepted':accepted}
        assert proposed>0, 'No actual draft-token activity recorded for '+mode
        output.write_text(json.dumps(report, indent=2) + '\n')
    report['passed'] = True
except Exception as error:
    report['error'] = str(error)
finally:
    try:
        choose(default)
        status = json.loads(subprocess.check_output([cli, 'models', 'show', model, '--json']))['model']
        report['default_restored'] = status['drafter']['verdict']['method']['_tag'] == ('DFlash2' if args.model=='inkling' else 'Mtp')
    except Exception as error:
        report['restore_error']=str(error)
    report['passed'] = report['passed'] and report['default_restored']
    output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)

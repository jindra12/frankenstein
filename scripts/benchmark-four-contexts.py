#!/usr/bin/env python3
"""Fill independent standard/deep contexts on both native GPU instances.

This does not change model settings. Full mode is deliberately expensive.
It cancels only its own requests if RAM approaches the operational reserve.
"""
import argparse
import concurrent.futures
import http.client
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
import time
import urllib.request
import uuid

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--smoke', action='store_true', help='4K/8K harness check; never proof of full capacity')
args = parser.parse_args()
models = {n: json.loads((root / '.oracle/registry' / (n + '-runtime.json')).read_text())['runtime_model_id']
          for n in ('inkling', 'qwen4')}
ports = {'inkling': 10106, 'qwen4': 10100}
logs = {'inkling': root / '.oracle/magnitude-isolation/inkling/logs/inference.log',
        'qwen4': Path.home() / '.magnitude/logs/inference.log'}
cli = str(Path.home() / '.magnitude/bin/magnitude')
environment = dict(os.environ, XDG_RUNTIME_DIR='/run/user/' + str(os.getuid()),
                   DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/' + str(os.getuid()) + '/bus')
gpus = {p.resolve() for p in Path('/sys/class/drm').glob('card[0-9]*/device')
        if (p / 'mem_info_vram_total').exists() and (p / 'vendor').read_text().strip() == '0x1002'}
assert len(gpus) == 1, 'Expected one automatically detected AMD GPU'
gpu = gpus.pop()
report = {'passed': False, 'smoke_only': args.smoke, 'results': [],
          'scope': 'Four independently salted filled prompts, concurrent submission, cache retention and unchanged native instance IDs'}
out = root / '.oracle/benchmarks' / ('four-contexts-smoke.json' if args.smoke else 'four-contexts-full.json')
stop = threading.Event()
pressure = threading.Event()
samples = []
connections = set()
connection_lock = threading.Lock()


def persist():
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + '\n')


def env(name):
    return {**environment, **({'MAGNITUDE_DEV_DATA_DIR': str(root / '.oracle/magnitude-isolation/inkling'),
                              'MAGNITUDE_DEV_PORT': '10106'} if name == 'inkling' else {})}


def state(name):
    data = json.loads(subprocess.check_output([cli, 'models', 'show', models[name], '--json'], env=env(name)))['model']
    residency = data['acquisitionState']['residencyState']
    assert residency['_tag'] == 'Ready' and residency['device']['backend'] == 'vulkan', residency
    assert data['contextChoice']['tokens'] == 524288, 'Configure requested deep capacity before this test'
    text = logs[name].read_bytes()[-8_000_000:].decode(errors='replace')
    instances = re.findall(r'model\.id=' + re.escape(models[name]) + r' model\.instance\.id=(\S+) residency\.state="ready"', text)
    assert instances, 'No native ready-instance identifier found'
    return {'instance_id': instances[-1], 'residency': residency}


def monitor():
    while not stop.is_set():
        values = {s.split(':')[0]: int(s.split()[1]) * 1024 for s in Path('/proc/meminfo').read_text().splitlines()}
        item = {'available': values['MemAvailable'], 'swap_used': values['SwapTotal'] - values['SwapFree']}
        for field in ('vram_used', 'gtt_used'):
            item[field] = int((gpu / ('mem_info_' + field)).read_text())
        samples.append(item)
        if item['available'] < 24_000_000_000:
            pressure.set()
            # Never unload either primary model to save a benchmark. Abort only
            # this harness's HTTP streams; native cancellation releases its work.
            with connection_lock:
                active = list(connections)
            for connection in active:
                try:
                    if connection.sock:
                        connection.sock.shutdown(socket.SHUT_RDWR)
                    connection.close()
                except OSError:
                    pass
            break
        stop.wait(.2)


def call(name, endpoint, body):
    assert not pressure.is_set(), 'Operational headroom guard triggered'
    req = urllib.request.Request(f'http://127.0.0.1:{ports[name]}/inference/anthropic/v1/' + endpoint,
                                 data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=7200) as response:
        return json.load(response)


def build(name, label, target):
    salt = 'oracle-context-' + str(uuid.uuid4())
    values = {key: uuid.uuid4().hex[:12] for key in ('beginning', 'middle', 'ending')}
    block = 'The archive records a quiet workshop, careful measurements, ordinary observations and a completed inventory.\n'

    def body(repeats):
        text = f"Independent record {salt}. beginning={values['beginning']}\n"
        text += block * (repeats // 2)
        text += f"\nmiddle={values['middle']}\n"
        text += block * (repeats - repeats // 2)
        text += f"\nending={values['ending']}\nReturn only JSON with the exact beginning, middle and ending values."
        return {'model': models[name], 'system': 'Read the entire archive and retrieve the three explicit markers exactly.',
                'messages': [{'role': 'user', 'content': text}], 'thinking': {'type': 'disabled'}}

    low, high = 0, target // 10
    best = None
    while low <= high:
        mid = (low + high) // 2
        candidate = body(mid)
        count = call(name, 'messages/count_tokens', candidate)['input_tokens']
        if count <= target - 512:
            best = (candidate, count)
            low = mid + 1
        else:
            high = mid - 1
    assert best and target - 1024 <= best[1] <= target - 512, best[1] if best else None
    return {'name': name, 'label': label, 'target': target, 'count': best[1], 'body': best[0],
            'salt': salt, 'markers': values}


def infer(job, repeat=False):
    start = time.monotonic()
    body = {'model':models[job['name']], 'messages':[
        {'role':'system','content':job['body']['system']}, *job['body']['messages']],
        'cache_salt':job['salt'],'reasoning_effort':'none',
        'max_tokens':128,'temperature':0,'stream':True,'stream_options':{'include_usage':True}}
    connection = http.client.HTTPConnection('127.0.0.1',ports[job['name']],timeout=7200)
    text=''
    usage=None
    first_token=None
    with connection_lock:
        connections.add(connection)
    try:
        assert not pressure.is_set()
        connection.request('POST','/inference/v1/chat/completions',json.dumps(body),{'Content-Type':'application/json'})
        response=connection.getresponse()
        assert response.status==200, response.read(2000).decode(errors='replace')
        for line in response:
            assert not pressure.is_set(), 'Cancelled test requests to preserve operational headroom'
            if not line.startswith(b'data:'):
                continue
            payload=line[5:].strip()
            if payload==b'[DONE]':break
            event=json.loads(payload)
            assert not event.get('error'), event.get('error')
            if event.get('usage'):usage=event['usage']
            for choice in event.get('choices') or []:
                chunk=(choice.get('delta') or {}).get('content') or ''
                if chunk and first_token is None:first_token=time.monotonic()-start
                text+=chunk
    finally:
        with connection_lock:
            connections.discard(connection)
        connection.close()
    assert usage is not None, 'No actual token usage returned'
    assert job['target']-1200 <= usage['prompt_tokens'] < job['target']-128, usage
    found = re.search(r'\{[^{}]+\}', text)
    retrieved = json.loads(found.group()) if found else {}
    cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens',0)
    return {'model': job['name'], 'context': job['label'], 'repeat': repeat,
            'target_tokens': job['target'], 'counted_input_tokens': job['count'],
            'seconds': time.monotonic() - start, 'time_to_first_token_seconds':first_token,'usage': usage,
            'marker_retrieval_passed': retrieved == job['markers'],
            'retained_cache_passed': cached >= .95 * job['count'] if repeat else None}


thread = threading.Thread(target=monitor, daemon=True)
thread.start()
try:
    report['before'] = {name: state(name) for name in models}
    persist()
    targets = [('standard', 4096 if args.smoke else 65536), ('deep', 8192 if args.smoke else 524288)]
    jobs = [build(name, label, target) for name in models for label, target in targets]
    report['prompts_prepared'] = [{k: j[k] for k in ('name', 'label', 'target', 'count')} for j in jobs]
    persist()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for future in concurrent.futures.as_completed([pool.submit(infer, job) for job in jobs]):
            report['results'].append(future.result())
            persist()
    report['after_fill'] = {name: state(name) for name in models}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for future in concurrent.futures.as_completed([pool.submit(infer, job, True) for job in jobs]):
            report['results'].append(future.result())
            persist()
    report['after'] = {name: state(name) for name in models}
    report['unchanged_instances'] = all(report['before'][n]['instance_id'] == report['after_fill'][n]['instance_id'] == report['after'][n]['instance_id'] for n in models)
    report['passed'] = report['unchanged_instances'] and all(r['marker_retrieval_passed'] and
        (not r['repeat'] or r['retained_cache_passed']) for r in report['results']) and not pressure.is_set()
except Exception as error:
    report['error'] = str(error)
finally:
    stop.set()
    thread.join(timeout=65)
    report['reserve_stop_triggered'] = pressure.is_set()
    if samples:
        report['minimum_available_memory_bytes'] = min(s['available'] for s in samples)
        report['peak_vram_bytes'] = max(s['vram_used'] for s in samples)
        report['peak_gtt_bytes'] = max(s['gtt_used'] for s in samples)
        report['swap_growth_bytes'] = samples[-1]['swap_used'] - samples[0]['swap_used']
        report['passed'] &= report['minimum_available_memory_bytes'] >= 20_000_000_000
    persist()
print(json.dumps(report, indent=2))
raise SystemExit(0 if report['passed'] else 1)

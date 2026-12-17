#!/usr/bin/env python3
"""Owner-approved native router/client configuration; no inference proxy code."""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.umask(0o077)
parser = argparse.ArgumentParser()
parser.add_argument('--clients', action='store_true', help='Apply client defaults after real inference passes')
args = parser.parse_args()
backup = ROOT / '.oracle/backups/chonk' / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
backup.mkdir(parents=True, exist_ok=True)

def save(path, data):
    if path.exists():
        shutil.copy2(path, backup / (path.parent.name + '-' + path.name))
    temporary = path.with_suffix(path.suffix + '.chonk-tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)

entries = []
for identifier, size in [('chonk', 64), ('chonk-256k', 256), ('chonk-deep', 512)]:
    entries.append({'id': identifier, 'provider': 'oracle', 'name': f'Nemo Chonk {size}K',
                    'wireModel': 'chonk', 'maxPromptTokens': size*1024-8192,
                    'maxContextWindowTokens': size*1024, 'maxOutputTokens': 8192,
                    'capabilities': {'supports': {'toolCalls': True, 'streaming': True,
                                                 'reasoning_effort': ['low', 'high', 'max']}}})
entry = entries[0]
if args.clients:
    report = json.loads((ROOT / 'benchmarks/chonk-functional.json').read_text())
    assert report['passed'], 'Real Chonk inference must pass before changing defaults'
    for path in [ROOT / 'config/copilot-providers.json', Path.home() / '.copilot/providers.json']:
        data = json.loads(path.read_text())
        data['models'] = entries + [m for m in data['models'] if m['id'] not in {e['id'] for e in entries}]
        save(path, data)
    subprocess.run(['copilot', 'config', 'model', 'oracle/chonk'], check=True)
    subprocess.run(['copilot', 'config', 'effortLevel', 'low'], check=True)
    from oracle.webui_admin import request
    settings = request(ROOT, '/api/v1/configs/models')
    (backup / 'webui-model-settings.json').write_text(json.dumps(settings, indent=2)+'\n')
    existing = {m['id']: m for m in request(ROOT, '/api/v1/models/all')}
    for model in entries:
        identifier = model['id']
        previous = existing.get(identifier, {})
        metadata = dict(previous.get('meta') or settings.get('DEFAULT_MODEL_METADATA') or {})
        metadata.update(description='AtomicChat uncensored Q4_K_M; separate Vulkan GPU server; three shared 512K slots.',
                        context_length=model['maxContextWindowTokens'])
        params = dict(previous.get('params') or {})
        params.update(num_ctx=model['maxContextWindowTokens'], max_tokens=8192, function_calling='native')
        params.setdefault('model_controls', {})['reasoning'] = {
            'label': 'Reasoning', 'default': 'low',
            'options': {level: {'label': level.capitalize(), 'params': {'reasoning_effort': level}}
                        for level in ('low', 'high', 'max')}}
        form = {'id': identifier, 'base_model_id': None if identifier == 'chonk' else 'chonk',
                'name': model['name'], 'params': params, 'meta': metadata, 'is_active': True}
        if previous:
            form['access_grants'] = previous.get('access_grants', [])
            (backup / (identifier + '-webui.json')).write_text(json.dumps(previous, indent=2)+'\n')
        request(ROOT, '/api/v1/models/model/update' if previous else '/api/v1/models/create', form)
    settings['DEFAULT_MODELS'] = 'chonk'
    saved = request(ROOT, '/api/v1/configs/models', settings)
    assert saved['DEFAULT_MODELS'] == 'chonk'
    visible = request(ROOT, '/api/models')
    assert {m['id'] for m in visible['data']} >= {e['id'] for e in entries}, 'Chonk profiles are absent from WebUI discovery'
    print('Chonk visible in WebUI and Copilot; default for new chats/sessions.')
else:
    verified = json.loads((ROOT / '.oracle/registry/chonk-atomic-uncensored-q4-k-m.json').read_text())
    assert verified['status'] == 'artifacts-verified'
    assert (ROOT / '.oracle/runtimes/chonk/bin/llama-server').exists()
    native = json.loads((ROOT / '.oracle/registry/qwen4-runtime.json').read_text())
    assert native['runtime'].startswith('magnitude-'), 'Qwen must be registered with Magnitude first'
    path = ROOT / '.oracle/llama-swap.json'
    data = json.loads(path.read_text())
    qwen = data['models']['qwen4']
    qwen.update(cmd=str(ROOT / 'scripts/run-magnitude.sh'), proxy='http://127.0.0.1:10100/inference',
                checkEndpoint='/v1/models', useModelName=native['runtime_model_id'],
                env=['ORACLE_MANAGED_PROXY=1', 'ORACLE_GPU_HOST_BUDGET_BYTES=38654705664'])
    data['models']['chonk'] = {
        'name': entry['name'], 'cmd': str(ROOT / 'scripts/run-chonk.sh'),
        'env': ['ORACLE_PORT=10132'], 'proxy': 'http://127.0.0.1:10132',
        'checkEndpoint': '/health', 'useModelName': 'chonk', 'ttl': 0, 'unloadTimeout': 60,
        'capacities': {'ram_gib': 80, 'gpu_slots': 1},
        'capabilities': {'in': ['text'], 'out': ['text'], 'tools': True, 'context': 524288, 'disableAuto': True},
        'metadata': {'processor': 'gpu', 'context_length': 524288}}
    groups = data['routing']['router']['settings']['groups']
    for group in groups.values():
        group['members'] = [m for m in group['members'] if m != 'chonk']
    groups['bonus']['members'].append('chonk')
    data.setdefault('hooks', {}).setdefault('on_startup', {})['preload'] = ['chonk']
    staged = backup / 'router-staged.json'
    staged.write_text(json.dumps(data, indent=2)+'\n')
    subprocess.run([str(ROOT / '.oracle/runtimes/llama-swap/280/llama-swap'), '-config', str(staged), '-validate'], check=True)
    save(path, data)
    print('Router config updated: Chonk boot preload, Qwen exclusively Magnitude, no Gufo startup.')

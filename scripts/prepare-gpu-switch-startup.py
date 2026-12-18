#!/usr/bin/env python3
"""Offline boot configuration: Gufo Qwen / Vulkan Chonk, native llama-swap swapping.

Run only by run-llama-swap.sh before its listener starts. Never starts a runtime.
"""
import copy
import datetime
import json
import os
from pathlib import Path
import socket

ROOT = Path(__file__).resolve().parents[1]

def assert_router_port_free(port):
    with socket.socket() as guard:
        # Match the router listener's restart semantics: closing TCP sessions
        # may leave TIME_WAIT sockets even after the old listener has exited.
        # This still rejects an actual listening socket; do not use SO_REUSEPORT.
        guard.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        guard.bind(('127.0.0.1', port))

def configure_router(data, root=ROOT):
    data = copy.deepcopy(data)
    qwen = data['models']['qwen4']
    qwen.update(cmd=str(root/'scripts/run-qwen-gufo.sh'),
                env=['ORACLE_MANAGED_PROXY=1', 'ORACLE_GPU_HOST_BUDGET_BYTES=38654705664', 'ORACLE_QWEN_SESSIONS=3'],
                proxy='http://127.0.0.1:10107', checkEndpoint='/health', useModelName='qwen4')
    groups = data['routing']['router']['settings']['groups']
    for group in groups.values():
        group['members'] = [m for m in group['members'] if m not in ('qwen4', 'chonk')]
    primary = groups['gpu-primary']
    primary.update(swap=True, persistent=True, exclusive=False)
    primary['members'] = ['qwen4', 'chonk'] + primary['members']
    data.setdefault('hooks', {}).setdefault('on_startup', {})['preload'] = ['qwen4']
    return data

def main():
    os.umask(0o077)
    # A running router watches its file. Refuse to touch it or start a hot reload.
    assert_router_port_free(int(os.environ.get('ORACLE_GATEWAY_PORT', '10110')))
    backup = ROOT/'.oracle/backups/qwen-chonk-switch'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup.mkdir(parents=True, exist_ok=True)
    def save(path, data, name):
        if path.exists():
            (backup/name).write_bytes(path.read_bytes())
        temp = path.with_suffix(path.suffix+'.switch-tmp')
        temp.write_text(json.dumps(data, indent=2)+'\n')
        temp.replace(path)
    lock = json.loads((ROOT/'config/qwen4.lock.json').read_text())
    assert lock['runtime_target'].startswith('Gufo'), 'Owner-selected Qwen runtime must be Gufo'
    # Remove registrations and watch roots, never model files or model headers.
    removed_ids = {'local:qwen4-35b-a3b-q4_k_m:d5a8fa3058a8'}
    def qwen_folder(value):
        name = Path(value).name.lower()
        return name.startswith('qwen4') or name in ('tenet-v3', 'swift-heretic-q5', lock['id'])
    for directory in [Path.home()/'.magnitude', ROOT/'.oracle/magnitude-isolation/inkling']:
        cache = directory/'cache/local-models-configuration.json'
        if cache.exists():
            data = json.loads(cache.read_text())
            for key in ('contexts', 'drafters', 'added'):
                for item in data.get(key, []):
                    if isinstance(item, dict) and item.get('modelId', '').startswith('local:qwen4-'):
                        removed_ids.add(item['modelId'])
            data['hidden'] = sorted(set(data.get('hidden', [])) | removed_ids)
            for key in ('contexts', 'drafters', 'added'):
                if key in data:
                    data[key] = [item for item in data[key] if not isinstance(item, dict) or item.get('modelId') not in removed_ids]
            data['roots'] = [r for r in data.get('roots', []) if not (r.get('kind') == 'Folder' and qwen_folder(r.get('path', '')))]
            save(cache, data, directory.name+'-cache.json')
        config = directory/'config.json'
        if config.exists():
            data = json.loads(config.read_text()); models = data.setdefault('models', {})
            models['hidden'] = sorted(set(models.get('hidden', [])) | removed_ids)
            if 'paths' in models:
                models['paths'] = [p for p in models['paths'] if not qwen_folder(p)]
            for key in ('contexts', 'drafters', 'added', 'locations'):
                if isinstance(models.get(key), dict):
                    models[key] = {k:v for k,v in models[key].items() if not k.startswith('local:qwen4-')}
            save(config, data, directory.name+'-config.json')
    registry = ROOT/'.oracle/registry/qwen4-runtime.json'
    previous = json.loads(registry.read_text())
    previous.update(runtime_model_id='qwen4', runtime='gufo-0.42.0-rocm',
                    speculation_default='dflash2', actual_inference_validated=False,
                    configuration_status='Restoration staged without runtime validation')
    previous.pop('runtime_quantization_label', None)
    previous.pop('validation_report', None)
    save(registry, previous, 'qwen-runtime.json')
    path = ROOT/'.oracle/llama-swap.json'
    save(path, configure_router(json.loads(path.read_text())), 'router.json')
    print('Boot config prepared: Gufo Qwen preloads; Qwen/Chonk swap; Magnitude Qwen registrations removed.')

if __name__ == '__main__':
    main()

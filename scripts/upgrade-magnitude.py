#!/usr/bin/env python3
"""Installation helper for upgrade-magnitude.sh; no inference or proxy implementation."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request

os.umask(0o077)
root = Path(__file__).resolve().parents[1]
action, version = sys.argv[1:]
if action != 'latest':
    assert re.fullmatch(r'\d+\.\d+\.\d+', version)
base = f'https://github.com/magnitudedev/magnitude/releases/download/%40magnitudedev/cli%40{version}'
lock = root / 'config/magnitude.lock.json'
backup_root = root / '.oracle/backups/magnitude-upgrade'
profiles = [Path.home()/'.magnitude', root/'.oracle/magnitude-isolation/inkling']

def download(url, path, digest=None, size=None):
    if not path.exists():
        part = path.with_suffix(path.suffix+'.part')
        subprocess.run(['curl', '-fL', '--retry', '3', '--connect-timeout', '15',
                        '--proto', '=https', '--proto-redir', '=https', '-o', str(part), url], check=True)
        if digest:
            assert hashlib.file_digest(part.open('rb'), 'sha256').hexdigest() == digest
        if size:
            assert part.stat().st_size == size
        part.replace(path)
    if digest:
        assert hashlib.file_digest(path.open('rb'), 'sha256').hexdigest() == digest
    if size:
        assert path.stat().st_size == size
    return path

def atomic_json(path, value):
    tmp = path.with_suffix('.json.upgrade')
    tmp.write_text(json.dumps(value, indent=2)+'\n')
    tmp.replace(path)

if action == 'latest':
    with urllib.request.urlopen('https://api.github.com/repos/magnitudedev/magnitude/releases/latest', timeout=30) as response:
        release = json.load(response)
    assert not release['draft'] and not release['prerelease']
    tag = release['tag_name']
    assert tag.startswith('@magnitudedev/cli@')
    latest = tag.removeprefix('@magnitudedev/cli@')
    assert re.fullmatch(r'\d+\.\d+\.\d+', latest)
    print(latest)
elif action == 'current':
    receipt = root/f'.oracle/magnitude-deployed-{version}.json'
    pin = json.loads(lock.read_text())
    installed = subprocess.check_output([str(Path.home()/'.magnitude/bin/magnitude'), '--version'], text=True).strip()
    valid = receipt.exists() and json.loads(receipt.read_text()).get('deployed') is True
    raise SystemExit(0 if valid and pin['version'] == installed == version and 'inference_patch' not in pin else 1)
elif action == 'stage':
    cache = root/'.oracle/downloads'
    metadata_path = download(f'https://api.github.com/repos/magnitudedev/magnitude/releases/tags/%40magnitudedev%2Fcli%40{version}', cache/f'magnitude-{version}-github.json')
    metadata = json.loads(metadata_path.read_text())
    assert metadata['tag_name'] == f'@magnitudedev/cli@{version}' and not metadata['draft'] and not metadata['prerelease']
    assets = {x['name']: x for x in metadata['assets']}
    published = assets['magnitude-release.json']
    digest = published['digest'].removeprefix('sha256:')
    assert re.fullmatch('[a-f0-9]{64}', digest)
    manifest_path = download(base+'/magnitude-release.json', cache/f'magnitude-{version}-manifest.json', digest, published['size'])
    manifest = json.loads(manifest_path.read_text())
    assert manifest['version'] == version
    artifacts = {x['id']: x for x in manifest['artifacts']}
    cli = artifacts['cli-only-linux-x64-gnu']
    engine = artifacts['icn-base-linux-x64-gnu']
    subprocess.run(['python3', str(root/'oracle/control.py'), 'guard', '--disk-bytes', str(5*(cli['bytes']+engine['bytes']))], check=True)
    for artifact, filename in [(cli, f'magnitude-{version}.tar.gz'), (engine, f'magnitude-{version}-stock-engine.tar.gz')]:
        published = assets[artifact['filename']]
        assert published['digest'] == 'sha256:'+artifact['sha256'] and published['size'] == artifact['bytes']
        download(base+'/'+artifact['filename'], cache/filename, artifact['sha256'], artifact['bytes'])
    backup = backup_root/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup.mkdir(parents=True)
    shutil.copy2(lock, backup/'magnitude.lock.json')
    for i, profile in enumerate(profiles):
        for name in ['config.json', 'cache/local-models-configuration.json']:
            path = profile/name
            if path.exists(): shutil.copy2(path, backup/f'{i}-{Path(name).name}')
    current = Path.home()/'.magnitude/cli/current'
    (backup/'previous-cli.txt').write_text(os.readlink(current)+'\n')
    atomic_json(lock, dict(version=version, source='https://github.com/magnitudedev/magnitude',
        commit=manifest['sourceCommit'], platform='linux-x64-gnu', url=base+'/'+cli['filename'],
        sha256=cli['sha256'], bytes=cli['bytes'], license='Apache-2.0',
        manifest_sha256=digest, native_build=engine['nativeBuild'], inference_assets=engine))
    print(f'Official artifacts verified. Private rollback snapshot: {backup}')
elif action == 'activate':
    pin = json.loads(lock.read_text()); assert pin['version'] == version and 'inference_patch' not in pin
    engine = pin['inference_assets']
    target = profiles[0]/'releases/artifacts'/version/'linux-x64-gnu'/engine['id']/engine['sha256']
    if not target.exists():
        staging = target.with_name(target.name+'.staging')
        staging.mkdir(parents=True, exist_ok=True)
        archive = root/f'.oracle/downloads/magnitude-{version}-stock-engine.tar.gz'
        assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest() == engine['sha256']
        with tarfile.open(archive) as bundle:
            bundle.extractall(staging, filter='data')
        atomic_json(staging/'installation.json', dict(nativeBuild=engine['nativeBuild'], schemaVersion=1))
        identity = json.loads(subprocess.check_output([str(staging/'bin/magnitude-inference'), 'version', '--json']))
        assert identity['native_build'] == engine['nativeBuild']
        staging.rename(target)
    manifest_dir = profiles[0]/'releases/manifests'/version
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_cache = manifest_dir/'magnitude-release.json'
    raw_manifest = root/f'.oracle/downloads/magnitude-{version}-manifest.json'
    assert hashlib.file_digest(raw_manifest.open('rb'), 'sha256').hexdigest() == pin['manifest_sha256']
    temporary = manifest_cache.with_suffix('.json.upgrade')
    shutil.copyfile(raw_manifest, temporary)
    temporary.replace(manifest_cache)
    subprocess.run(['python3', str(root/'scripts/magnitude-activate.py')], check=True)
    for profile in profiles:
        path = profile/'config.json'
        data = json.loads(path.read_text())
        data['pinnedVersion'] = version
        atomic_json(path, data)
    print('Official engine installed and CLI switched atomically; model configuration untouched.')
elif action == 'reload':
    def wait_idle():
        deadline = time.monotonic()+600
        while True:
            with urllib.request.urlopen('http://127.0.0.1:10110/api/events', timeout=10) as stream:
                for line in stream:
                    if line.startswith(b'data:'):
                        event = json.loads(line[5:])
                        if event.get('type') == 'inflight':
                            snapshot = json.loads(event['data']); assert snapshot['operation'] == 'snapshot'
                            active = snapshot.get('requests') or []
                            break
                else: raise RuntimeError('No router request snapshot')
            if not active: break
            if time.monotonic() >= deadline: raise RuntimeError('Requests still active: staged upgrade left unapplied; rerun when idle.')
            print(f'Waiting for {len(active)} active request(s); no cancellation.', flush=True)
            time.sleep(5)
    for model in ['qwen4', 'inkling']:
        wait_idle()
        profile = profiles[0 if model == 'qwen4' else 1]
        log_path = profile/'logs/inference.log'
        previous_header = log_path.read_text(errors='replace').rsplit('MAGNITUDE_ICN_READY ', 1)[-1].splitlines()[0]
        req = urllib.request.Request('http://127.0.0.1:10110/api/models/unload/'+model, data=b'', method='POST')
        with urllib.request.urlopen(req, timeout=60) as response: response.read()
        with urllib.request.urlopen('http://127.0.0.1:10110/upstream/'+model+'/v1/models', timeout=180) as response: response.read()
        print(f'{model}: stock service restarted through maintained router controls.', flush=True)
        profile = profiles[0 if model == 'qwen4' else 1]
        ready_deadline = time.monotonic()+600
        expected_build = json.loads(lock.read_text())['native_build']
        while True:
            log = (profile/'logs/inference.log').read_text(errors='replace')
            current = log.rsplit('MAGNITUDE_ICN_READY ', 1)[-1]
            if current.splitlines()[0] != previous_header and expected_build in current.splitlines()[0] and current.rsplit('residency.state=', 1)[-1].startswith('"ready"'):
                break
            if time.monotonic() >= ready_deadline:
                raise RuntimeError(f'{model}: stock engine did not finish loading within 600s; inspect native logs.')
            time.sleep(2)
        print(f'{model}: verified official native build and actual model readiness.', flush=True)
    atomic_json(root/f'.oracle/magnitude-deployed-{version}.json', dict(deployed=True, passed=False,
        version=version, native_build=json.loads(lock.read_text())['native_build'], validation='pending'))
elif action == 'record':
    report_path = root/f'benchmarks/{datetime.date.today()}-magnitude-{version}.json'
    boundary_path = root/f'benchmarks/{datetime.date.today()}-magnitude-{version}-row-budget.json'
    assert json.loads(report_path.read_text()).get('functional_passed') and json.loads(boundary_path.read_text())['passed']
    pin = json.loads(lock.read_text())
    for model in ['qwen4', 'inkling']:
        registry = root/f'.oracle/registry/{model}-runtime.json'
        data = json.loads(registry.read_text())
        data['runtime'] = f'magnitude-{version}-vulkan'
        data['native_build'] = pin['native_build']
        for field in ['inference_patch', 'scheduler_patch']: data.pop(field, None)
        data['runtime_validation'] = str(report_path.relative_to(root))
        if model == 'qwen4': data['row_budget_validation'] = str(boundary_path.relative_to(root))
        atomic_json(registry, data)
    atomic_json(root/f'.oracle/magnitude-deployed-{version}.json', dict(deployed=True, passed=json.loads(report_path.read_text())['passed'], version=version,
        native_build=json.loads(lock.read_text())['native_build'], evidence=[str(report_path), str(boundary_path)]))
else:
    raise SystemExit('Unknown action')

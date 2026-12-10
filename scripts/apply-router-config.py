#!/usr/bin/env python3
"""Apply a validated router config only after tracked inference is idle."""
import argparse
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('staged', type=Path)
parser.add_argument('--wait-seconds', type=int, default=600)
args = parser.parse_args()
staged = args.staged.resolve()
assert staged.is_relative_to(root / '.oracle') and staged.is_file()
subprocess.run([str(root / '.oracle/runtimes/llama-swap/280/llama-swap'), '-config', str(staged), '-validate'], check=True)
deadline = time.monotonic() + args.wait_seconds
while True:
    with urllib.request.urlopen('http://127.0.0.1:10110/api/events', timeout=10) as stream:
        for line in stream:
            if not line.startswith(b'data:'):
                continue
            event = json.loads(line[5:])
            if event.get('type') == 'inflight':
                snapshot = json.loads(event['data'])
                assert snapshot['operation'] == 'snapshot', 'Expected initial inflight snapshot'
                active = snapshot.get('requests') or []
                break
        else:
            raise RuntimeError('No initial request snapshot received')
    if not active:
        break
    if time.monotonic() >= deadline:
        raise SystemExit('Active requests remain; config was not changed')
    print('Waiting for active inference to finish before config migration.', flush=True)
    time.sleep(2)
live = root / '.oracle/llama-swap.json'
backup = root / '.oracle/backups/router' / (datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '.json')
backup.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(live, backup)
subprocess.run(['systemctl', '--no-ask-password', 'stop', 'oracle-gateway.service'], check=True)
try:
    temporary = live.with_suffix('.json.apply')
    shutil.copyfile(staged, temporary)
    temporary.replace(live)
finally:
    subprocess.run(['systemctl', '--no-ask-password', 'start', 'oracle-gateway.service'], check=True)
print('Router migration applied after an idle request snapshot; GPU preloading follows the native startup hook.')

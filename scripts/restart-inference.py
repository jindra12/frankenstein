#!/usr/bin/env python3
"""Manual inference recovery via the existing router and systemd service.

Usage:
  ./scripts/restart-inference.py                    # print plan only
  ./scripts/restart-inference.py --status           # read-only activity
  ./scripts/restart-inference.py --restart          # refuse active requests
  ./scripts/restart-inference.py --restart --cancel-active

Run from a host terminal, outside any agent served by this inference stack.
Incident report: https://github.com/magnitudedev/magnitude/issues/571
Restarting drops live in-memory contexts for ALL router-managed models.
Saved conversations remain in their clients. No model/config/driver changes,
reboot, inference prompts, raw process kills or automatic restart loop.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
UNIT = 'oracle-gateway.service'


def systemctl(action):
    subprocess.run(['systemctl', '--no-ask-password', action, UNIT], check=True, timeout=90)


def post(router, path):
    request = urllib.request.Request(router.base+path, data=b'', method='POST')
    with router.opener.open(request, timeout=60) as response:
        response.read()  # Response may be JSON, plain text, or empty.


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--restart', action='store_true', help='Explicitly restart the inference service once')
    modes.add_argument('--status', action='store_true', help='Only run the existing read-only model monitor')
    parser.add_argument('--cancel-active', action='store_true', help='Also interrupt client runs and cancel tracked requests through clear-queue.sh')
    parser.add_argument('--wait-seconds', type=int, default=300, help='Native readiness deadline after restart (default: 300)')
    args = parser.parse_args()
    if args.cancel_active and not args.restart:
        parser.error('--cancel-active requires --restart')
    if not 10 <= args.wait_seconds <= 1800:
        parser.error('--wait-seconds must be between 10 and 1800')
    if args.status:
        return subprocess.run([sys.executable, str(ROOT/'scripts/model-status.py')], cwd=ROOT).returncode
    if not args.restart:
        parser.print_help()
        print('\nPlan: check/cancel requests -> pause router -> restart oracle-gateway once -> resume -> observe new native readiness. No action performed.')
        return 0
    os.umask(0o077)
    lock_path = ROOT/'.oracle/inference-restart.lock'
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another restart helper is already running.')
        queue_tools = runpy.run_path(str(ROOT/'scripts/clear-queue.py'))
        queue_tools['stop_comfyui']()
        Router = queue_tools['Router']
        router = Router('http://127.0.0.1:10110')
        try:
            requests, paused = router.snapshot()
        except (OSError, ValueError, RuntimeError):
            if not args.cancel_active:
                raise RuntimeError('Cannot establish router state. Explicit --cancel-active is required to recover an unresponsive router.')
            requests, paused = [], None
        if paused is True:
            raise RuntimeError('Router was already paused; preserving that state. Resume it deliberately before restarting.')
        if requests and not args.cancel_active:
            raise RuntimeError(f'{len(requests)} active request(s): stop clients first or explicitly use --cancel-active.')
        if args.cancel_active and paused is not None:
            result = subprocess.run([str(ROOT/'scripts/clear-queue.sh'), '--wait-seconds', '15'], cwd=ROOT, timeout=120)
            if result.returncode not in (0, 2):
                raise RuntimeError('Queue cancellation did not finish. Stop client retries before restarting.')
            requests, _ = router.snapshot()
            if requests:
                raise RuntimeError('Requests are still arriving. Stop the retrying clients before restarting.')
        configuration = json.loads((ROOT/'.oracle/llama-swap.json').read_text())
        expected = configuration.get('hooks', {}).get('on_startup', {}).get('preload', [])
        logs = {'qwen4': Path.home()/'.magnitude/logs/inference.log',
                'inkling': ROOT/'.oracle/magnitude-isolation/inkling/logs/inference.log'}
        registry = ROOT/'.oracle/registry/qwen4-runtime.json'
        if registry.exists() and json.loads(registry.read_text()).get('runtime', '').startswith('gufo-'):
            logs.pop('qwen4', None)
        positions = {name: path.stat().st_size if path.exists() else 0 for name, path in logs.items()}
        observed = {name: '' for name in logs}
        print('Restarting inference once; live model contexts will be discarded. Stop remote client retries separately.', flush=True)
        pause_owned = False
        try:
            if paused is False:
                post(router, '/api/models/pause')
                pause_owned = True
            systemctl('restart')
            deadline = time.monotonic()+args.wait_seconds
            while True:
                try:
                    _, now_paused = router.snapshot()
                    if pause_owned and now_paused:
                        post(router, '/api/models/resume')
                    pause_owned = False
                    break
                except (OSError, ValueError, RuntimeError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError('Router did not return after restart.')
                    time.sleep(2)
            if not expected:
                print('Router restarted. No startup models are configured, so model readiness was not checked.', flush=True)
                return 0
            last_pending = None
            while time.monotonic() < deadline:
                for name, path in logs.items():
                    if not path.exists():
                        continue
                    size = path.stat().st_size
                    if size < positions[name]:
                        positions[name] = 0
                        observed[name] = ''
                    with path.open('rb') as stream:
                        stream.seek(positions[name])
                        chunk = stream.read(2*1024*1024)
                        positions[name] = stream.tell()
                    observed[name] = (observed[name]+chunk.decode(errors='replace'))[-2*1024*1024:]
                    if 'residency.release.reason=Failure' in observed[name] or ('ERROR' in observed[name] and 'device lost:' in observed[name]):
                        raise RuntimeError(f'{name}: new native failure after restart. Recovery FAILED; no second restart will be attempted.')
                result = subprocess.run([sys.executable, str(ROOT/'scripts/model-status.py'), '--json', '--sample-seconds', '0.5'], cwd=ROOT, capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    rows = {row['id']: row for row in json.loads(result.stdout)['models']}
                    pending = [name for name in expected if name not in rows or rows[name]['router_state'] != 'ready'
                               or (name in logs and (rows[name].get('native_state') != 'ready' or 'MAGNITUDE_ICN_READY ' not in observed[name]))]
                    if not pending:
                        print('Restart complete: configured startup models reached native Ready. No inference prompt was sent.', flush=True)
                        return 0
                    if pending != last_pending:
                        print('Waiting for readiness: '+', '.join(pending), flush=True)
                        last_pending = pending
                time.sleep(2)
            raise RuntimeError('Readiness deadline expired. Recovery is unconfirmed; inspect model-status.py and native logs. No automatic retry performed.')
        finally:
            if pause_owned:
                try:
                    post(router, '/api/models/resume')
                except (OSError, ValueError):
                    print('Could not restore router availability. Use scripts/clear-queue.sh --resume after checking the service.', file=sys.stderr)
    return 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print('Restart helper: '+str(error), file=sys.stderr)
        raise SystemExit(1)

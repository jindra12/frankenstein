#!/usr/bin/env python3
"""Cancel client runs and the maintained router's tracked inference queue.

No prompts, model-setting edits, service restarts or process killing. Only the
explicit --reset-runtime option uses upstream pause/unload/resume semantics.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def stop_comfyui():
    """Stop the render unit and all its children using systemd's control group."""
    unit = 'oracle-comfyui.service'
    subprocess.run(['systemctl', '--user', '--no-ask-password', 'stop', unit],
                   check=True, timeout=105)
    result = subprocess.run(['systemctl', '--user', 'show', unit,
                             '-p', 'ActiveState', '-p', 'MainPID'],
                            capture_output=True, text=True, check=True, timeout=5)
    state = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    if state.get('ActiveState') not in ('inactive', 'failed') or state.get('MainPID') != '0':
        raise RuntimeError('ComfyUI shutdown is unconfirmed: '+str(state))
    print('ComfyUI stopped, including its render workers.', flush=True)
    return state


class Router:
    def __init__(self, base):
        parsed = urllib.parse.urlsplit(base)
        if (parsed.scheme != 'http' or parsed.hostname != '127.0.0.1'
                or parsed.username or parsed.password or parsed.path not in ('', '/')
                or parsed.query or parsed.fragment):
            raise ValueError('Router URL must be an HTTP loopback address, without credentials or a path')
        self.base = base.rstrip('/')
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def post(self, path, timeout=10):
        request = urllib.request.Request(self.base + path, data=b'', method='POST')
        with self.opener.open(request, timeout=timeout) as response:
            return json.load(response)

    def snapshot(self):
        deadline = time.monotonic() + 8
        paused = None
        size = 0
        with self.opener.open(self.base + '/api/events', timeout=5) as response:
            for line in response:
                size += len(line)
                if size > 4_000_000 or time.monotonic() > deadline:
                    break
                if not line.startswith(b'data:'):
                    continue
                event = json.loads(line[5:])
                data = event.get('data', {})
                data = json.loads(data) if isinstance(data, str) else data
                if event.get('type') == 'pauseChanged':
                    paused = data.get('paused')
                if event.get('type') == 'inflight' and data.get('operation') == 'snapshot':
                    return data.get('requests') or [], paused
        raise RuntimeError('No initial request snapshot received; no cancellation attempted')


def opencode_api(*args):
    result = subprocess.run(['opencode', 'api', *args], cwd=ROOT, text=True,
                            capture_output=True, timeout=12, check=True)
    return json.loads(result.stdout)


def interrupt_opencode(requests):
    if not shutil.which('opencode'):
        return []
    # Session IDs on remote requests belong to the remote CLI's own service.
    # Never submit those IDs to a different local OpenCode instance.
    associated = set()
    for request in requests:
        headers = {k.lower(): v for k, v in request.get('req_headers', {}).items()}
        if 'tailscale-user-login' not in headers and 'x-forwarded-for' not in headers:
            associated.update(headers[k] for k in ('x-opencode-session', 'x-opencode-session-id') if headers.get(k))
    interrupted = []
    seen = set()
    path = '/api/session?limit=100'
    deadline = time.monotonic() + 30
    while path:
        if time.monotonic() > deadline:
            raise TimeoutError('OpenCode session listing exceeded its maintenance deadline')
        page = opencode_api('GET', path)
        sessions = page.get('data', []) if isinstance(page, dict) else page
        if not sessions:
            break
        for session in sessions:
            if session['id'] in seen:
                continue
            seen.add(session['id'])
            clock = session.get('time') or {}
            busy = (clock.get('busy') or 0) > (clock.get('idle') or 0)
            ours = (session.get('model') or {}).get('providerID') == 'oracle'
            if session['id'] in associated or busy and ours:
                result = opencode_api('session.interrupt', '--param', 'sessionID=' + session['id'])
                if result.get('interrupted'):
                    interrupted.append(session['id'])
        cursor = (page.get('cursor') or {}).get('next') if isinstance(page, dict) else None
        next_path = '/api/session?cursor=' + urllib.parse.quote(cursor, safe='') if cursor else None
        if next_path == path:
            break
        path = next_path
    return interrupted


def interrupt_webui():
    if not (ROOT / '.oracle/webui-data/webui.db').exists():
        return []
    sys.path.insert(0, str(ROOT))
    # Existing owner-authorized admin helper; no tokens printed or persisted.
    from oracle.webui_admin import owner_token
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {'Authorization': 'Bearer ' + owner_token(ROOT)}

    def call(path, post=False):
        request = urllib.request.Request('http://127.0.0.1:3000' + path,
                                         data=b'' if post else None, headers=headers)
        with opener.open(request, timeout=8) as response:
            return json.load(response)

    canceled = []
    for run in call('/api/v1/runs').get('runs', []):
        run_id = run['id'] if isinstance(run, dict) else run
        try:
            call('/api/v1/runs/' + urllib.parse.quote(run_id, safe='') + '/cancel', True)
            canceled.append(run_id)
        except urllib.error.HTTPError as error:
            if error.code != 404:  # Completed between listing and cancellation.
                raise
    return canceled


def clear(router, wait_seconds, stop_sources=True, reset=False):
    comfyui = stop_comfyui()
    initial, paused = router.snapshot()
    warnings = []
    sources = {}
    if stop_sources:
        for name, operation in [('OpenCode', lambda: interrupt_opencode(initial)),
                                ('WebUI', interrupt_webui)]:
            try:
                sources[name] = len(operation())
                print(f'{name}: interrupted {sources[name]} run(s).', flush=True)
            except Exception as error:
                # Do not echo subprocess stderr, request headers or credentials.
                warnings.append(f'{name} cancellation unavailable ({type(error).__name__}); stop its chat manually if it retries.')
    else:
        warnings.append('Router-only mode: client agents may retry; stop their chats separately.')
    if any('tailscale-user-login' in {k.lower() for k in r.get('req_headers', {})}
           for r in initial):
        warnings.append('A remote client was present. Stop its chat on that device to prevent new retries.')
    canceled = set()
    deadline = time.monotonic() + wait_seconds
    empty_since = None
    requests = initial
    while True:
        for request in requests:
            try:
                router.post('/api/inflight/' + urllib.parse.quote(request['id'], safe='') + '/cancel')
                canceled.add(request['id'])
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
        requests, _ = router.snapshot()
        now = time.monotonic()
        if not requests:
            empty_since = empty_since if empty_since is not None else now
            if now - empty_since >= 2:
                break
        else:
            empty_since = None
        if now >= deadline:
            break
        time.sleep(0.5)
    if reset:
        if paused is None:
            raise RuntimeError('Cannot establish original pause state; refusing runtime reset')
        print('Explicit runtime reset: unloading models and discarding live in-memory contexts.', flush=True)
        # Upstream pause also gates new requests and stops native model processes.
        # If this fails, do not claim recovery or silently restart another service.
        router.post('/api/models/pause', timeout=60)
        if not paused:
            router.post('/api/models/resume')
        requests, _ = router.snapshot()
    result = {'comfyui': comfyui, 'canceled_router_requests': len(canceled), 'interrupted_sources': sources,
              'remaining_requests': len(requests), 'runtime_reset': reset,
              'warnings': warnings,
              'scope': 'Tracked router requests; normal cancellation does not prove native GPU kernels have stopped'}
    for warning in warnings:
        print('Warning: ' + warning, file=sys.stderr)
    print(json.dumps(result, indent=2))
    return 1 if requests else 2 if warnings else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--status', action='store_true', help='Read-only request summary; no client or runtime changes')
    mode.add_argument('--reset-runtime', action='store_true', help='Also unload models; LOSES live in-memory context caches')
    mode.add_argument('--resume', action='store_true', help='Resume a server left paused by an interrupted explicit reset')
    parser.add_argument('--router-only', action='store_true', help='Skip client-run interruption; retries can return')
    parser.add_argument('--wait-seconds', type=int, default=15, help='Queue-drain waiting period (3–60, default 15)')
    parser.add_argument('--router-url', default='http://127.0.0.1:10110', help='Loopback router URL')
    args = parser.parse_args()
    if not 3 <= args.wait_seconds <= 60:
        parser.error('--wait-seconds must be between 3 and 60')
    os.umask(0o077)
    router = Router(args.router_url)
    try:
        if args.status:
            requests, paused = router.snapshot()
            comfyui = runpy.run_path(str(ROOT/'scripts/model-status.py'))['comfy_status']({}, 0)
            print(json.dumps({'paused': paused, 'comfyui': comfyui, 'requests': [
                {'id': r['id'], 'model': r.get('model'),
                 'seconds': round(r.get('elapsed_ms', 0) / 1000, 1),
                 'response_bytes': r.get('resp_bytes', 0)} for r in requests]}, indent=2))
            return 0
        if args.resume:
            print(json.dumps(router.post('/api/models/resume')))
            return 0
        return clear(router, args.wait_seconds, not args.router_only, args.reset_runtime)
    except Exception as error:
        print(f'Queue clear did not complete ({type(error).__name__}). No success claimed. '
              'If an explicit reset was interrupted, use --status; use --resume if paused.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

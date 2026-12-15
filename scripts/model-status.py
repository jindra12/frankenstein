#!/usr/bin/env python3
"""Read-only llama-swap monitor. No prompts, cancellations or runtime controls."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def comfy_process():
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            command = (proc/'cmdline').read_bytes().split(b'\0')
            if not any(b'/ComfyUI-' in part and part.endswith(b'/main.py') for part in command):
                continue
            stat = (proc/'stat').read_text().rsplit(')', 1)[1].split()
            gpu_bytes = 0
            clients = set()
            for path in (proc/'fdinfo').iterdir():
                try:
                    fields = dict(line.split(':', 1) for line in path.read_text().splitlines() if ':' in line)
                    client = fields.get('drm-client-id')
                    if client is None or client in clients:
                        continue
                    clients.add(client)
                    for kind in ('gtt', 'vram'):
                        if fields.get('drm-resident-'+kind):
                            value, unit = fields['drm-resident-'+kind].split()
                            gpu_bytes += int(value)*{'KiB':1024, 'MiB':1024**2, 'bytes':1}[unit]
                except (OSError, ValueError, KeyError):
                    continue
            return {'pid':int(proc.name), 'ticks':int(stat[11])+int(stat[12]),
                    'rss_gib':round(int(stat[21])*os.sysconf('SC_PAGE_SIZE')/1024**3, 2),
                    'gpu_mapped_gib':round(gpu_bytes/1024**3, 2)}
        except (OSError, ValueError, IndexError):
            continue
    return {}


def comfy_status(before, elapsed):
    process = comfy_process()
    cpu = None
    if process and process.get('pid') == before.get('pid') and elapsed > 0:
        cpu = round(100*(process['ticks']-before['ticks'])/os.sysconf('SC_CLK_TCK')/elapsed, 1)
    row = {'id':'comfyui', 'name':'ComfyUI', 'condition':'inactive',
           'router_state':'external', 'native_state':None, 'active_requests':0,
           'oldest_request_seconds':0, 'response_bytes':0, 'sample_response_bytes':0,
           'possibly_stalled_requests':0, 'cpu_percent':cpu,
           **{k:v for k,v in process.items() if k != 'ticks'}}
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open('http://127.0.0.1:8188/queue', timeout=2) as response:
            queue = json.load(response)
        row['active_requests'] = len(queue.get('queue_running', []))
        row['pending_requests'] = len(queue.get('queue_pending', []))
        row['condition'] = 'rendering' if row['active_requests'] else 'queued' if row['pending_requests'] else 'idle / ready'
        row['detail'] = f"{row['active_requests']} running render(s), {row['pending_requests']} queued. Queue presence does not prove render progress."
    except (OSError, ValueError):
        row['condition'] = 'unresponsive' if process else 'inactive'
        row['detail'] = 'ComfyUI queue API unavailable.'
    if process:
        row['detail'] += f" PID {process['pid']}; CPU {cpu if cpu is not None else 'unknown'}%; process RAM {process['rss_gib']} GiB; GPU-mapped RAM {process['gpu_mapped_gib']} GiB (may overlap process RAM)."
    return row


def consume_event(event, models, requests, history, now):
    """Keep only status counters; never retain headers, addresses or request bodies."""
    data = event.get('data')
    if isinstance(data, str):
        data = json.loads(data)
    if event.get('type') == 'modelStatus' and isinstance(data, list):
        models.clear()
        for model in data:
            models[model['id']] = {k: model[k] for k in ('id', 'name', 'state', 'aliases') if k in model}
    elif event.get('type') == 'inflight' and isinstance(data, dict):
        operation = data.get('operation')
        if operation == 'snapshot':
            requests.clear()
            incoming = data.get('requests') or []
        elif operation in ('upsert', 'add', 'update'):
            incoming = [data.get('request') or data]
        elif operation in ('delete', 'remove'):
            request = data.get('request') or data
            raw_id = request.get('id') or data.get('requestId')
            if raw_id is not None:
                requests.pop(hashlib.sha256(str(raw_id).encode()).hexdigest(), None)
            return
        else:
            return
        for request in incoming:
            if 'id' not in request or 'model' not in request:
                continue
            key = hashlib.sha256(str(request['id']).encode()).hexdigest()
            count = max(0, int(request.get('resp_bytes') or 0))
            previous = history.get(key)
            if previous is None or count < previous['bytes'] or now < previous['last_progress']:
                previous = {'bytes': count, 'last_progress': now, 'observed_since': now,
                            'last_increase': None}
            elif count > previous['bytes']:
                previous.update(bytes=count, last_progress=now, last_increase=now)
            prior_sample = requests.get(key)
            delta = max(0, count-prior_sample['bytes']) if prior_sample else 0
            sample_delta = (prior_sample.get('sample_response_bytes', 0) if prior_sample else 0) + delta
            history[key] = previous
            requests[key] = {'model': request['model'], 'bytes': count, 'sample_response_bytes': sample_delta,
                             'age_seconds': max(0, float(request.get('elapsed_ms') or 0) / 1000),
                             'last_progress': previous['last_progress'],
                             'last_increase': previous['last_increase']}


def sample(url, duration, history, api_key=None):
    models, requests = {}, {}
    headers = {'Accept': 'text/event-stream'}
    if api_key:
        headers['Authorization'] = 'Bearer ' + api_key
    request = urllib.request.Request(url.rstrip('/') + '/api/events', headers=headers)
    deadline = time.monotonic() + duration
    event_lines = []
    got_snapshot = False
    # Bound even an idle SSE read. A timeout ends this sample rather than hanging.
    with urllib.request.urlopen(request, timeout=max(1, duration)) as response:
        while time.monotonic() < deadline:
            try:
                line = response.readline()
            except (TimeoutError, socket.timeout):
                break
            if not line:
                break
            line = line.decode('utf-8').rstrip('\r\n')
            if line.startswith('data:'):
                event_lines.append(line[5:].lstrip())
            elif not line and event_lines:
                event = json.loads('\n'.join(event_lines))
                data = event.get('data')
                if isinstance(data, str):
                    data = json.loads(data)
                if event.get('type') == 'inflight' and isinstance(data, dict) and data.get('operation') == 'snapshot':
                    got_snapshot = True
                consume_event(event, models, requests, history, time.time())
                event_lines.clear()
    if not models or not got_snapshot:
        raise RuntimeError('Router did not supply both model status and an initial request snapshot.')
    return models, requests


def native_states():
    """Supplement process-ready router status with available native GPU residency logs."""
    result = {}
    for model, logfile in [('qwen4', Path.home()/'.magnitude/logs/inference.log'),
                           ('inkling', ROOT/'.oracle/magnitude-isolation/inkling/logs/inference.log')]:
        registry = ROOT/f'.oracle/registry/{model}-runtime.json'
        try:
            registration = json.loads(registry.read_text())
            target = registration['runtime_model_id']
            if registration.get('runtime', '').startswith('gufo-'):
                try:
                    with urllib.request.urlopen('http://127.0.0.1:10107/health', timeout=2) as response:
                        if json.load(response).get('status') == 'ok':
                            result[model] = 'ready'
                except urllib.error.HTTPError as error:
                    if error.code == 503:
                        result[model] = 'loading'
                continue
            with logfile.open('rb') as stream:
                stream.seek(max(0, logfile.stat().st_size - 262144))
                lines = stream.read().decode('utf-8', errors='replace').splitlines()
            state = None
            for line in lines:
                if 'MAGNITUDE_ICN_READY ' in line:
                    state = None
                if f'model.id={target} ' in line:
                    match = re.search(r'residency.state="([^"]+)"', line)
                    if match:
                        state = match.group(1)
            if state:
                result[model] = state
        except (OSError, KeyError, ValueError):
            pass
    return result


def summarize(models, requests, now, stall_after, sample_seconds, native=None):
    rows = []
    for key, model in sorted(models.items()):
        active = [r for r in requests.values() if r['model'] == key or r['model'] in model.get('aliases', [])]
        state = model.get('state', 'unknown').lower()
        residency = (native or {}).get(key)
        growing = any(r.get('sample_response_bytes', 0) > 64 for r in active)
        tiny_updates = any(0 < r.get('sample_response_bytes', 0) <= 64 for r in active)
        quiet = min((max(0, now-r['last_progress']) for r in active), default=0)
        if growing:
            condition = 'streaming'
            detail = 'Response bytes increasing; token generation/content not inspected.'
        elif state in ('starting', 'loading') or residency == 'loading':
            condition, detail = 'loading', 'Runtime reports model loading.'
        elif tiny_updates:
            condition, detail = 'low-byte activity', 'Only small byte updates observed; could be keepalive heartbeats, not generated tokens.'
        elif active and quiet >= stall_after:
            condition = 'possibly stalled'
            detail = f'No response-byte increase observed for {quiet:.0f}s; could still be prefill or a wait.'
        elif active:
            condition = 'waiting / quiet'
            detail = f'No response-byte increase observed for {quiet:.0f}s; stall not established.'
        elif residency in ('vacant', 'absent', 'unloaded'):
            condition, detail = 'unloaded', 'Router process is available; native model weights are not resident.'
        elif residency == 'loading':
            condition, detail = 'loading', 'Native residency log reports loading.'
        elif state == 'ready':
            condition = 'idle / ready'
            detail = 'No active requests.' + (' Native weights ready.' if residency == 'ready' else ' Weight residency not independently verified.')
        elif state in ('stopped', 'unloaded', 'inactive'):
            condition, detail = 'inactive', 'Registered but not running.'
        elif state in ('failed', 'error'):
            condition, detail = 'failed', 'Router reports a failed runtime.'
        else:
            condition, detail = state, 'Router-reported state.'
        stalled_count = sum(max(0, now-r['last_progress']) >= stall_after for r in active)
        rows.append({'id': key, 'name': model.get('name') or key, 'condition': condition,
                     'router_state': state, 'native_state': residency, 'active_requests': len(active),
                     'oldest_request_seconds': round(max((r['age_seconds'] for r in active), default=0), 1),
                     'response_bytes': sum(r['bytes'] for r in active),
                     'sample_response_bytes': sum(r.get('sample_response_bytes', 0) for r in active),
                     'possibly_stalled_requests': stalled_count, 'detail': detail})
    return rows


def system_resources():
    output = {}
    try:
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                output['ram_available_gib'] = round(int(line.split()[1])/1048576, 1)
        for dev in Path('/sys/class/drm').glob('card[0-9]*/device'):
            busy = dev/'gpu_busy_percent'
            if busy.exists():
                output['gpu_busy_percent'] = int(busy.read_text())
    except (OSError, ValueError):
        pass
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:10110', help='llama-swap base URL')
    parser.add_argument('--sample-seconds', type=float, default=3, help='Observe response-byte progress (default: 3)')
    parser.add_argument('--stalled-after', type=float, default=120, help='Observed quiet time before a possible-stall warning')
    parser.add_argument('--watch', nargs='?', const=5, type=float, metavar='SECONDS', help='Repeat until Ctrl+C; default interval 5 seconds')
    parser.add_argument('--json', action='store_true', help='Output JSON; one object per sample in watch mode')
    parser.add_argument('--api-key-file', type=Path, help='Optional router API key file; never printed')
    parser.add_argument('--state-file', type=Path, default=ROOT/'.oracle/model-status-state.json', help='Private observation counters, not conversation data')
    args = parser.parse_args()
    if not 0 < args.sample_seconds <= 60 or args.stalled_after <= 0 or (args.watch is not None and args.watch <= 0):
        parser.error('Sample must be in (0, 60]; other intervals must be positive.')
    history = {}
    try:
        history = json.loads(args.state_file.read_text())
        if not isinstance(history, dict):
            history = {}
    except (OSError, ValueError):
        pass
    api_key = args.api_key_file.read_text().strip() if args.api_key_file else None
    try:
        while True:
            started = time.monotonic()
            render_before = comfy_process()
            try:
                router_error = None
                try:
                    models, requests = sample(args.url, args.sample_seconds, history, api_key)
                except (OSError, ValueError, RuntimeError) as error:
                    models, requests = {}, {}
                    router_error = str(error)
                now = time.time()
                rows = summarize(models, requests, now, args.stalled_after, args.sample_seconds, native_states())
                rows.append(comfy_status(render_before, time.monotonic()-started))
                history = {key: value for key, value in history.items() if key in requests}
                args.state_file.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w', dir=args.state_file.parent, prefix='.model-status-', delete=False) as stream:
                    temporary = Path(stream.name)
                    json.dump(history, stream)
                temporary.replace(args.state_file)
                report = {'checked_at': dt.datetime.now(dt.timezone.utc).isoformat(),
                          'sample_seconds': round(time.monotonic()-started, 2),
                          'resources': system_resources(), 'models': rows, 'router_error': router_error}
                if args.json:
                    print(json.dumps(report), flush=True)
                else:
                    if args.watch is not None and sys.stdout.isatty():
                        print('\033[2J\033[H', end='')
                    print(f"Model status — {report['checked_at']} | {report['resources']}")
                    print(f"{'MODEL':<23} {'CONDITION':<19} {'REQ':>3} {'AGE':>8} {'BYTES':>10} {'+BYTES':>8} {'STALL?':>6}")
                    for row in rows:
                        print(f"{row['name'][:23]:<23} {row['condition']:<19} {row['active_requests']:>3} {row['oldest_request_seconds']:>7.0f}s {row['response_bytes']:>10} {row['sample_response_bytes']:>8} {row['possibly_stalled_requests']:>6}")
                        if row['id'] == 'comfyui' or row['condition'] in ('possibly stalled', 'waiting / quiet', 'low-byte activity'):
                            print('  '+row['detail'])
                    if router_error:
                        print('Router unavailable: '+router_error, file=sys.stderr)
                    print('Streaming = increasing response bytes; not proof of useful tokens. Possible stalls are observational, not confirmed deadlocks.', flush=True)
            except (OSError, ValueError, RuntimeError) as error:
                if args.json:
                    print(json.dumps({'error': str(error), 'models': None}), flush=True)
                else:
                    print(f'Monitor error: {error}. Model state is unknown; no requests were changed.', file=sys.stderr)
                if args.watch is None:
                    return 1
            if args.watch is None:
                return 0
            time.sleep(max(0, args.watch-(time.monotonic()-started)))
    except KeyboardInterrupt:
        return 0


if __name__ == '__main__':
    raise SystemExit(main())

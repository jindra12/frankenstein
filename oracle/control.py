#!/usr/bin/env python3
"""Dependency-free inventory and resource admission calculator, version 0.1.0."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / '.oracle'
RAM_HEADROOM = 20_000_000_000


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def inventory(storage_path=ROOT):
    mem = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key, value = line.split(':', 1)
        mem[key] = int(value.strip().split()[0]) * 1024
    disk = shutil.disk_usage(storage_path)
    pci = []
    for device in sorted(Path('/sys/bus/pci/devices').glob('*')):
        driver = device / 'driver'
        pci.append({'address': device.name, 'vendor': read(device / 'vendor'),
                    'device': read(device / 'device'),
                    'driver': driver.resolve().name if driver.exists() else None})
    gpus = []
    for card in sorted(Path('/sys/class/drm').glob('card*')):
        if not re.fullmatch(r'card\d+',card.name):
            continue
        device=card/'device'
        gpus.append({key: read(device / key) for key in (
            'mem_info_vram_total', 'mem_info_vram_used',
            'mem_info_gtt_total', 'mem_info_gtt_used', 'gpu_busy_percent')})
    nodes = {}
    for name in ('/dev/kfd', '/dev/dri/renderD128', '/dev/accel/accel0'):
        nodes[name] = {'exists': Path(name).exists(),
                       'read_write': os.access(name, os.R_OK | os.W_OK)}
    return {'timestamp_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'kernel': platform.release(), 'architecture': platform.machine(),
            'os_release': read('/etc/os-release'),
            'product': read('/sys/class/dmi/id/product_name'),
            'cpu': next((x.split(':', 1)[1].strip() for x in
                         Path('/proc/cpuinfo').read_text().splitlines()
                         if x.startswith('model name')), None),
            'memory': {k: mem.get(k) for k in ('MemTotal', 'MemAvailable', 'SwapTotal')},
            'storage': {'path': str(storage_path), 'total': disk.total, 'free': disk.free,
                        'free_fraction': disk.free / disk.total},
            'devices': nodes, 'pci': pci, 'gpus': gpus,
            'swappiness': read('/proc/sys/vm/swappiness')}


def admission(snapshot, ram_bytes=0, disk_bytes=0):
    if any(type(x) is not int or x < 0 for x in (ram_bytes, disk_bytes)):
        raise ValueError('allocation sizes must be nonnegative integer bytes')
    available = snapshot['memory']['MemAvailable']
    disk = snapshot['storage']
    reasons = []
    if available - ram_bytes < RAM_HEADROOM:
        reasons.append('allocation violates 20GB RAM headroom')
    if (disk['free'] - disk_bytes) * 5 < disk['total']:
        reasons.append('allocation violates 20% free filesystem space')
    return {'allowed': not reasons, 'reasons': reasons,
            'ram_budget_bytes': max(0, available - RAM_HEADROOM),
            'disk_budget_bytes': max(0, disk['free'] - (disk['total'] + 4) // 5)}


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('preflight')
    guard = sub.add_parser('guard')
    guard.add_argument('--ram-bytes', type=int, default=0)
    guard.add_argument('--disk-bytes', type=int, default=0)
    cp = sub.add_parser('checkpoint')
    cp.add_argument('name')
    cp.add_argument('module')
    sub.add_parser('status')
    sub.add_parser('incomplete')
    args = parser.parse_args()
    if args.command == 'preflight':
        data = inventory()
        atomic_json(STATE / 'hardware.json', data)
        print(json.dumps(data, indent=2))
    elif args.command == 'guard':
        result = admission(inventory(), args.ram_bytes, args.disk_bytes)
        print(json.dumps(result, indent=2))
        return 0 if result['allowed'] else 3
    elif args.command == 'checkpoint':
        atomic_json(STATE / 'checkpoints' / (args.name + '.json'), {
            'module': args.module, 'script_sha256': hashlib.sha256(
                (ROOT / 'modules' / args.module).read_bytes()).hexdigest(),
            'timestamp_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'verification_scope': 'module checks only; see docs/VALIDATION.md'})
    elif args.command == 'status':
        for path in sorted((STATE / 'checkpoints').glob('*.json')):
            print(path.stem, path.read_text().strip())
        print('Deployment gaps:')
        print((ROOT / 'config/components.json').read_text())
    elif args.command == 'incomplete':
        print('Full installation incomplete. See config/components.json.', file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)

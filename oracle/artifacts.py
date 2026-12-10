#!/usr/bin/env python3
"""Download only reviewed artifact locks; never execute model repository code."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.parse import quote

from control import ROOT, STATE, admission, atomic_json, inventory


def matches(path, item):
    if not path.is_file() or path.is_symlink() or path.stat().st_size != item['bytes']:
        return False
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest() == item['sha256']


def main():
    os.umask(0o077)
    manifest_path = Path(sys.argv[1]).resolve()
    if manifest_path.parent != ROOT / 'config':
        raise ValueError('only repository-reviewed config locks are accepted')
    manifest = json.loads(manifest_path.read_text())
    if not re.fullmatch(r'[a-z0-9-]+', manifest['id']):
        raise ValueError('invalid model identifier')
    # Specialist acquisition must not trigger the live runtimes' folder watchers.
    storage_class = manifest.get('storage_class', 'models')
    if storage_class not in ('models', 'specialists'):
        raise ValueError('unsupported artifact storage class')
    directory = STATE / storage_class / manifest['id']
    directory.mkdir(parents=True, exist_ok=True)
    total = sum(item['bytes'] for item in manifest['artifacts'])
    if not admission(inventory(directory), disk_bytes=total)['allowed']:
        raise RuntimeError('download exceeds resource reserve')
    for item in manifest['artifacts']:
        if not (re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', item['repository'])
                and re.fullmatch(r'[0-9a-f]{40}', item['revision'])
                and re.fullmatch(r'[0-9a-f]{64}', item['sha256'])
                and re.fullmatch(r'[A-Za-z0-9_.-]+', item['filename'])
                and type(item['bytes']) is int and item['bytes'] > 0):
            raise ValueError('invalid artifact lock')
        destination = directory / item['filename']
        partial = directory / (item['filename'] + '.part')
        if destination.is_symlink() or partial.is_symlink():
            raise ValueError('artifact paths cannot be symbolic links')
        if destination.exists():
            if not matches(destination, item):
                raise ValueError(f'checksum mismatch; existing file preserved: {destination}')
            print(f'Verified {destination.name}', flush=True)
            continue
        remote_name=item.get('source_filename',item['filename'])
        remote_path=PurePosixPath(remote_name)
        if (remote_path.is_absolute() or '..' in remote_path.parts or '.' in remote_path.parts
                or str(remote_path)!=remote_name or not re.fullmatch(r'[A-Za-z0-9_./-]+',remote_name)):
            raise ValueError('invalid remote artifact path')
        url = f"https://huggingface.co/{item['repository']}/resolve/{item['revision']}/{quote(remote_name,safe='/')}"
        subprocess.run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                        '--connect-timeout', '20', '--retry', '3', '--continue-at', '-',
                        '--max-filesize', str(item['bytes']), '--output', str(partial), url], check=True)
        if not matches(partial, item):
            raise ValueError(f'checksum mismatch; partial file preserved for investigation: {partial}')
        partial.replace(destination)
        print(f'Verified {destination.name}', flush=True)
    atomic_json(STATE / 'registry' / (manifest['id'] + '.json'), {
        'id': manifest['id'], 'status': 'artifacts-verified',
        'manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'inference_validated': False, 'directory': str(directory),
        'storage_class': storage_class,
        'runtime_registered': False if storage_class == 'specialists' else None})


if __name__ == '__main__':
    main()

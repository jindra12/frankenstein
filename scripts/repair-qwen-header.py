#!/usr/bin/env python3
"""Restore a damaged header only when the resulting file exactly matches its pinned SHA256."""
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
lock = json.loads((root/'config/qwen4.lock.json').read_text())
weights = next(a for a in lock['artifacts'] if a['role'] == 'weights')
path = root/'.oracle/models'/lock['id']/weights['filename']
assert path.is_file() and not path.is_symlink() and path.stat().st_size == weights['bytes']
with path.open('rb') as current:
    if current.read(4)==b'GGUF':
        print('GGUF header is already valid; installation separately verifies the full artifact checksum.')
        raise SystemExit(0)

with path.open('r+b') as stream:
    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    original = stream.read(64)
    if original[:4] == b'GGUF':
        print('GGUF header is already valid; installation separately verifies the full artifact checksum.')
    else:
        cache = root/'.oracle/downloads'/f"{lock['id']}-original-header.bin"
        cache.parent.mkdir(parents=True, exist_ok=True)
        if not cache.exists():
            url = f"https://huggingface.co/{weights['repository']}/resolve/{weights['revision']}/{weights.get('source_filename',weights['filename'])}?download=true"
            subprocess.run(['curl','-fsSL','--range','0-63','--max-filesize','4096',url,'-o',str(cache)],check=True)
        header = cache.read_bytes()
        assert len(header) == 64 and header[:4] == b'GGUF'
        digest = hashlib.sha256(header)
        stream.seek(64)
        while block := stream.read(8*1024*1024): digest.update(block)
        assert digest.hexdigest() == weights['sha256'], 'More than the header is damaged: original file preserved.'
        directory = root/'.oracle/backups/gguf-header'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        directory.mkdir(parents=True,mode=0o700)
        (directory/'original-header.bin').write_bytes(original)
        stream.seek(0);stream.write(header);stream.flush();os.fsync(stream.fileno())
        stream.seek(0)
        assert hashlib.file_digest(stream,'sha256').hexdigest() == weights['sha256']
        (directory/'repair.json').write_text(json.dumps({'model':lock['id'],'bytes_replaced':64,'sha256':weights['sha256'],'source_revision':weights['revision']},indent=2)+'\n')
        print('Restored header; full GGUF checksum exactly matches the official pinned file.')

#!/usr/bin/env python3
"""Install the verified CLI bundle in Magnitude's documented headless layout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

os.umask(0o077)
root = Path(__file__).resolve().parents[1]
pin = json.loads((root / 'config/magnitude.lock.json').read_text())
archive = root / '.oracle/downloads' / f"magnitude-{pin['version']}.tar.gz"
assert hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest() == pin['sha256']
directory = Path.home() / '.magnitude'
destination = directory / 'cli' / pin['version']
destination.mkdir(parents=True, exist_ok=True)
with tarfile.open(archive) as bundle:
    for member in bundle.getmembers():
        assert member.isfile() and '/' not in member.name and member.name not in ('.', '..')
        # Refuse to overwrite links created outside this installer.
        assert not (destination / member.name).is_symlink()
    for member in bundle.getmembers():
        content = bundle.extractfile(member).read()
        path = destination / member.name
        if path.exists() and path.read_bytes() == content:
            continue
        temporary = path.with_name(path.name + '.oracle-new')
        temporary.write_bytes(content)
        temporary.chmod(member.mode & 0o777)
        temporary.replace(path)
for path, target in ((directory / 'cli/current', pin['version']),
                     (directory / 'bin/magnitude', '../cli/current/magnitude')):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        if os.readlink(path) == target:
            continue
        if path == directory / 'cli/current' and path.resolve().parent == (directory / 'cli').resolve():
            previous = directory / 'cli/oracle-previous'
            temporary = previous.with_name('oracle-previous.new')
            temporary.symlink_to(os.readlink(path))
            temporary.replace(previous)
            temporary = path.with_name('current.oracle-new')
            temporary.symlink_to(target)
            temporary.replace(path)
            continue
        raise RuntimeError(f'Existing installation link preserved: {path}')
    if path.exists():
        raise RuntimeError(f'Existing installation preserved: {path}')
    path.symlink_to(target)
assert subprocess.check_output([str(destination / 'magnitude'), '--version'], text=True).strip() == pin['version']
print('Canonical Magnitude CLI layout installed.')

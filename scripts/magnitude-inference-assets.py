#!/usr/bin/env python3
"""Install verified upstream planner data and native libraries beside our build."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tarfile

root = Path(__file__).resolve().parents[1]
pin = json.loads((root / 'config/magnitude.lock.json').read_text())
assets = pin['inference_assets']
destination = Path(sys.argv[1]).resolve()
assert destination.is_relative_to(root / '.oracle/runtimes/magnitude-inference')
archive = root / '.oracle/downloads' / f"magnitude-{pin['version']}-inference-assets.tar.gz"
archive.parent.mkdir(parents=True, exist_ok=True)
if not archive.exists():
    partial = archive.with_suffix('.part')
    subprocess.run(['curl', '--fail', '--location', '--proto', '=https', '--proto-redir', '=https',
                    '--retry', '3', '--connect-timeout', '15', '--max-filesize', str(assets['bytes']),
                    '--output', str(partial), assets['url']], check=True)
    assert partial.stat().st_size == assets['bytes']
    assert hashlib.file_digest(partial.open('rb'), 'sha256').hexdigest() == assets['sha256']
    partial.replace(archive)
assert archive.stat().st_size == assets['bytes']
assert hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest() == assets['sha256']
with tarfile.open(archive) as source:
    for member in source:
        parts = Path(member.name).parts
        assert not Path(member.name).is_absolute() and '..' not in parts
        if not parts or parts[0] not in ('runtime', 'catalog') or member.isdir():
            continue
        assert member.isfile(), member.name
        target = destination.joinpath(*parts)
        content = source.extractfile(member).read()
        if target.exists() and target.read_bytes() == content:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.new')
        temporary.write_bytes(content)
        temporary.chmod(member.mode & 0o777)
        temporary.replace(target)
planner = destination / 'catalog/model-planner-inputs.bundle'
assert hashlib.file_digest(planner.open('rb'), 'sha256').hexdigest() == assets['planner_sha256']
print('Exact upstream planner bundle and runtime libraries verified; custom binary preserved.')

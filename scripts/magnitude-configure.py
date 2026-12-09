#!/usr/bin/env python3
"""Pin the installed runtime and keep its API local; preserve existing settings."""
import json
import os
from pathlib import Path

os.umask(0o077)
root = Path(__file__).resolve().parents[1]
directory = Path.home() / '.magnitude'
directory.mkdir(mode=0o700, exist_ok=True)
path = directory / 'config.json'
data = json.loads(path.read_text()) if path.exists() else {}
if path.exists():
    backup = directory / 'config.oracle-original.json'
    if not backup.exists():
        backup.write_bytes(path.read_bytes())
data.update({'pinnedVersion': '0.3.23', 'autoDownloadUpdates': False,
             'modelsDirectory': str(root / '.oracle' / 'models')})
network = data.setdefault('network', {})
network.update({'enabled': False, 'requireApiKey': True})
temporary = directory / 'config.oracle-tmp.json'
temporary.write_text(json.dumps(data, indent=2) + '\n')
temporary.replace(path)
print('Magnitude 0.3.23 pinned; remote network access disabled; model directory set.')

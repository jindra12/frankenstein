#!/usr/bin/env python3
"""Prepare upstream Magnitude's isolated Inkling profile; never copy weights."""
import json
import os
from pathlib import Path
import shutil

os.umask(0o077)
root = Path(__file__).resolve().parents[1]
original = Path.home() / '.magnitude'
profile = root / '.oracle/magnitude-isolation/inkling'
profile.mkdir(parents=True, exist_ok=True)
pin = json.loads((root / 'config/magnitude.lock.json').read_text())
target = profile / 'config.json'
config = json.loads(target.read_text()) if target.exists() else {}
config.update(pinnedVersion=pin['version'], autoDownloadUpdates=False,
              modelsDirectory=str(root / '.oracle/models'))
config['network'] = {'enabled': False}
manifest = root / 'config/inkling.lock.json'
model_folder = json.loads(manifest.read_text())['id'] if manifest.exists() else 'inkling-v3-1'
paths = config.setdefault('models', {}).get('paths', [])
config['models']['paths'] = list(dict.fromkeys(paths + [str(root / '.oracle/models' / model_folder)]))
content = json.dumps(config, indent=2) + '\n'
if not target.exists() or target.read_text() != content:
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(content)
    temporary.replace(target)
# Upstream checksums and file locks protect its shared downloaded runtime assets.
# Model settings, kernel tuning, context caches and ownership remain independent.
release_cache = profile / 'releases'
if not release_cache.exists():
    release_cache.symlink_to(original / 'releases', target_is_directory=True)
assert release_cache.resolve() == (original / 'releases').resolve()
cache = profile / 'cache'
cache.mkdir(exist_ok=True)
settings = cache / 'local-models-configuration.json'
if not settings.exists() and (original / 'cache' / settings.name).exists():
    shutil.copy2(original / 'cache' / settings.name, settings)
print('Official isolated Inkling profile prepared on loopback port 10106; weights shared by path.')

#!/usr/bin/env python3
"""Register the approved Gufo artifacts; this does not change the live router."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'oracle'))
from artifacts import matches
from control import atomic_json

os.umask(0o077)
lock = json.loads((ROOT / 'config/qwen4.lock.json').read_text())
folder = ROOT / '.oracle/specialists' / lock['id']
for artifact in lock['artifacts']:
    assert matches(folder / artifact['filename'], artifact), artifact['filename']
registry = ROOT / '.oracle/registry/qwen4-runtime.json'
previous = json.loads(registry.read_text()) if registry.exists() else {}
# A successful validation on the reference host is not proof on a fresh install.
validated = (previous.get('id') == lock['id'] and
             previous.get('runtime') == 'gufo-0.42.0-rocm' and
             previous.get('actual_inference_validated', False))
atomic_json(registry, {
    'id': lock['id'], 'runtime_model_id': 'qwen4', 'processor': 'gpu',
    'runtime': 'gufo-0.42.0-rocm', 'quantization': lock['quantization'],
    'checkpoint_source': lock['source'], 'directory': str(folder),
    'conversation_context': lock['conversation_context_target'],
    'deep_context_target': lock['deep_context_target'],
    'deep_context_validated': False, 'speculation_default': 'dflash2',
    'actual_inference_validated': validated,
})
print('Gufo Qwen registry written; no live router or Magnitude mutation.')

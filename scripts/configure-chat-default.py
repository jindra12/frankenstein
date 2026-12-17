#!/usr/bin/env python3
"""Boot-time native client defaults; no inference requests or model operations."""
import shutil
import subprocess
import time
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from oracle.webui_admin import request
if shutil.which('copilot'):
    subprocess.run(['copilot', 'config', 'model', 'oracle/qwen4'], check=True)
for attempt in range(90):
    try:
        settings = request(ROOT, '/api/v1/configs/models')
        if settings.get('DEFAULT_MODELS') != 'qwen4':
            settings['DEFAULT_MODELS'] = 'qwen4'
            request(ROOT, '/api/v1/configs/models', settings)
        print('Qwen default applied; Chonk profiles retained.')
        subprocess.run([str(ROOT/'.oracle/runtimes/webui-tools/bin/python'),
                        str(ROOT/'scripts/configure-webui-chat-media.py')], check=True)
        break
    except Exception:
        if attempt == 89:
            raise
        time.sleep(2)

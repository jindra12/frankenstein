#!/usr/bin/env python3
"""Create persistent local web-chat secrets and data without printing them."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

os.umask(0o077)
root=Path(__file__).resolve().parents[1]
directory=root/'.oracle/secrets'
directory.mkdir(parents=True,exist_ok=True)
key_path=directory/'webui-secret'
if not key_path.exists():key_path.write_text(secrets.token_hex(32)+'\n')
api_key=(directory/'oracle-api-key').read_text().strip()
secret=key_path.read_text().strip()
environment={
    'WEBUI_SECRET_KEY':secret,'OPENAI_API_KEY':api_key,'OPENAI_API_KEYS':api_key,
    'RAG_OPENAI_API_KEY':api_key,
}
assert all('\n' not in value and '\r' not in value for value in environment.values())
(directory/'webui.env').write_text(''.join(f'{key}={value}\n' for key,value in environment.items()))
for name in ['cache','static']:(root/'.oracle/webui-data'/name).mkdir(parents=True,exist_ok=True)
shutil.copyfile(root/'config/opencode-client.json',root/'.oracle/webui-data/static/opencode-client.json')
shutil.copyfile(root/'config/opencode-well-known.json',root/'.oracle/webui-data/static/opencode-well-known.json')
shutil.copyfile(root/'scripts/copilot-client-setup.sh',root/'.oracle/webui-data/static/copilot-client-setup.sh')
shutil.copyfile(root/'scripts/browser-ai-setup.sh',root/'.oracle/webui-data/static/browser-ai-setup.sh')
print('Persistent web-chat data and secret files prepared; no secrets printed.')

subprocess.run([sys.executable,str(root/'scripts/configure-webui-embeddings.py')],check=True)

subprocess.run([sys.executable,str(root/'scripts/configure-webui-defaults.py')],check=True)

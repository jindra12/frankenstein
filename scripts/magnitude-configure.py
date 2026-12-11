#!/usr/bin/env python3
"""Pin the installed runtime and keep its API local; preserve existing settings."""
import json
import os
from pathlib import Path
import secrets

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
version = json.loads((root / 'config/magnitude.lock.json').read_text())['version']
data.update({'pinnedVersion': version, 'autoDownloadUpdates': False,
             'modelsDirectory': str(root / '.oracle' / 'models')})
network = data.setdefault('network', {})
secret_path=root/'.oracle/secrets/magnitude-network-key'
secret_path.parent.mkdir(parents=True,exist_ok=True)
if not secret_path.exists():secret_path.write_text(secrets.token_urlsafe(32)+'\n')
network.update({'enabled': True, 'bind': '127.0.0.1', 'requireApiKey': True})
network.setdefault('apiKey',secret_path.read_text().strip())
hosts=set(network.get('allowedHosts',[]))
status=root/'.oracle/tailscale-status.json'
if status.exists():
    hostname=json.loads(status.read_text()).get('Self',{}).get('DNSName','').rstrip('.')
    if hostname:hosts.add(hostname)
network['allowedHosts']=sorted(hosts)
temporary = directory / 'config.oracle-tmp.json'
temporary.write_text(json.dumps(data, indent=2) + '\n')
temporary.replace(path)
print(f'Magnitude {version} pinned; network access enabled on loopback with the private tailnet hostname allowed. No key printed.')

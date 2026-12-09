#!/usr/bin/env python3
"""Resolve public GHCR release to an immutable digest; never persist its token."""
import json
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
version='v0.14.0'
with urllib.request.urlopen('https://ghcr.io/token?service=ghcr.io&scope=repository:open-webui/open-webui:pull',timeout=30) as response:
    token=json.load(response)['token']
request=urllib.request.Request('https://ghcr.io/v2/open-webui/open-webui/manifests/'+version,
    headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json'})
with urllib.request.urlopen(request,timeout=30) as response:
    digest=response.headers['Docker-Content-Digest']
    manifest=json.load(response)
assert digest.startswith('sha256:') and len(digest)==71
lock={'version':version,'source':'https://github.com/open-webui/open-webui',
      'image':'ghcr.io/open-webui/open-webui@'+digest,'index_digest':digest,
      'platforms':[m.get('platform') for m in manifest.get('manifests',[])]}
(ROOT/'config/open-webui.lock.json').write_text(json.dumps(lock,indent=2)+'\n')
print('Pinned Open WebUI',version,digest)

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import json,pathlib,shutil,sys
root=pathlib.Path(sys.argv[1]);config=root/'config/opencode-client.json'
assert json.loads(config.read_text())['providers']['oracle']['settings']['apiKey']=='tailscale'
destination=root/'.oracle/webui-data/static';destination.mkdir(parents=True,exist_ok=True)
for source in [config,root/'config/opencode-well-known.json']:
    target=destination/source.name;shutil.copyfile(source,target);target.chmod(0o644)
print('Native OpenCode provider discovery published through existing private WebUI static files.')
PY

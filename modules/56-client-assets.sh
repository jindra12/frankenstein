#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import json,pathlib,shutil,sys,zipfile
root=pathlib.Path(sys.argv[1]);config=root/'config/opencode-client.json'
assert json.loads(config.read_text())['providers']['oracle']['settings']['apiKey']=='tailscale'
destination=root/'.oracle/webui-data/static';destination.mkdir(parents=True,exist_ok=True)
for source in [config,root/'config/opencode-well-known.json']:
    target=destination/source.name;shutil.copyfile(source,target);target.chmod(0o644)
bundle=destination/'codex-history.zip'
if bundle.exists():
    history=destination/'codex-history';history.mkdir(exist_ok=True)
    with zipfile.ZipFile(bundle) as archive:
        for name in archive.namelist():
            if not name.endswith('.json'):continue
            data=archive.read(name);session=json.loads(data)
            assert pathlib.PurePosixPath(name).name==name
            assert session['info']['id']+'.json'==name
            target=history/name;target.write_bytes(data);target.chmod(0o644)
            if session['info']['id']=='ses_62c917a4aaba50ac952fe1fdb79631cb':
                target=destination/'codex-main.json';target.write_bytes(data);target.chmod(0o644)
print('Native OpenCode provider discovery published through existing private WebUI static files.')
PY

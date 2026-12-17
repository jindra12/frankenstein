#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/scripts/publish-client-assets.py" "$ROOT"
python3 - "$ROOT" <<'PY'
import json,pathlib,sys,zipfile
root=pathlib.Path(sys.argv[1]);destination=root/'.oracle/webui-data/static'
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

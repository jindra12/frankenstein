#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/session-migrate.lock.json').read_text())
wheel=root/'.oracle/downloads'/lock['wheel']['filename'];wheel.parent.mkdir(parents=True,exist_ok=True)
if not wheel.exists():
    temporary=wheel.with_suffix('.whl.part')
    subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--output',str(temporary),lock['wheel']['url']],check=True)
    assert hashlib.sha256(temporary.read_bytes()).hexdigest()==lock['wheel']['sha256']
    temporary.replace(wheel)
assert wheel.stat().st_size==lock['wheel']['bytes']
assert hashlib.sha256(wheel.read_bytes()).hexdigest()==lock['wheel']['sha256']
environment=root/'.oracle/runtimes/session-migrate'/lock['version']
if not (environment/'bin/python').exists():subprocess.run([sys.executable,'-m','venv',str(environment)],check=True)
subprocess.run([str(environment/'bin/python'),'-m','pip','install','--no-cache-dir','--no-index','--no-deps',str(wheel)],check=True)
subprocess.run([str(environment/'bin/smigrate'),'--version'],check=True)
PY

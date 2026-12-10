#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated Node asset for this platform.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --disk-bytes 300000000 --ram-bytes 200000000
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/node.lock.json').read_text());archive=root/'.oracle/downloads'/lock['asset']['filename']
archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    partial=archive.with_suffix('.xz.part');subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--output',str(partial),lock['asset']['url']],check=True)
    assert hashlib.sha256(partial.read_bytes()).hexdigest()==lock['asset']['sha256'];partial.replace(archive)
assert archive.stat().st_size==lock['asset']['bytes'] and hashlib.sha256(archive.read_bytes()).hexdigest()==lock['asset']['sha256']
destination=root/'.oracle/runtimes/node';destination.mkdir(parents=True,exist_ok=True)
with tarfile.open(archive) as source:source.extractall(destination,filter='data')
subprocess.run([str(destination/('node-v'+lock['version']+'-linux-x64')/'bin/node'),'--version'],check=True)
PY

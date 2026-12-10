#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated uv asset for this platform in the current lock.' >&2; exit 3; }
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/uv.lock.json').read_text())
archive=root/'.oracle/downloads/uv-0.13.13-linux-amd64.tar.gz';archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    temporary=archive.with_suffix('.gz.part')
    subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--output',str(temporary),lock['asset']['url']],check=True)
    with temporary.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
    temporary.replace(archive)
assert archive.stat().st_size==lock['asset']['bytes']
with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
destination=root/'.oracle/runtimes/uv'/lock['version'];destination.mkdir(parents=True,exist_ok=True)
with tarfile.open(archive) as source:source.extractall(destination,filter='data')
subprocess.run([str(destination/'uv-x86_64-unknown-linux-gnu/uv'),'--version'],check=True)
PY

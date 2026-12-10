#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated OpenCode asset for this platform.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --disk-bytes 700000000
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/opencode.lock.json').read_text())
archive=root/'.oracle/downloads/opencode-2.5.1-linux-x64.tar.gz';archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    partial=archive.with_suffix(archive.suffix+'.part')
    subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--continue-at','-','--output',str(partial),lock['asset']['url']],check=True)
    with partial.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
    partial.replace(archive)
assert archive.stat().st_size==lock['asset']['bytes']
with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
destination=root/'.oracle/runtimes/opencode'/lock['version'];destination.mkdir(parents=True,exist_ok=True)
with tarfile.open(archive) as source:source.extractall(destination,filter='data')
subprocess.run([str(destination/'opencode'),'--version'],check=True)
PY

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated llama-swap asset for this platform.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --disk-bytes 150000000
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/llama-swap.lock.json').read_text())
archive=root/'.oracle/downloads/llama-swap-280-linux-amd64.tar.gz';archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    partial=archive.with_suffix(archive.suffix+'.part')
    subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--continue-at','-','--output',str(partial),lock['asset']['url']],check=True)
    with partial.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
    partial.replace(archive)
assert archive.stat().st_size==lock['asset']['bytes']
with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['asset']['sha256']
destination=root/'.oracle/runtimes/llama-swap'/lock['version'];destination.mkdir(parents=True,exist_ok=True)
with tarfile.open(archive) as source:source.extractall(destination,filter='data')
subprocess.run([str(destination/'llama-swap'),'-version'],check=True)
PY

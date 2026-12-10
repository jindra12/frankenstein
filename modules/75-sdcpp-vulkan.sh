#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated stable-diffusion.cpp asset for this platform.' >&2; exit 3; }
python3 "$ROOT/oracle/control.py" guard --disk-bytes 500000000 --ram-bytes 1000000000
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,zipfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/sdcpp.lock.json').read_text());archive=root/'.oracle/downloads'/lock['asset']['filename'];archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    partial=archive.with_suffix('.zip.part');subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--output',str(partial),lock['asset']['url']],check=True)
    assert hashlib.sha256(partial.read_bytes()).hexdigest()==lock['asset']['sha256'];partial.replace(archive)
assert archive.stat().st_size==lock['asset']['bytes'] and hashlib.sha256(archive.read_bytes()).hexdigest()==lock['asset']['sha256']
destination=root/'.oracle/runtimes/sdcpp'/lock['source_commit'];destination.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(archive) as source:
    for member in source.infolist():
        target=(destination/member.filename).resolve();assert target.is_relative_to(destination.resolve())
    source.extractall(destination)
for file in destination.rglob('*'):
    if file.name in ['sd-cli','sd-server'] or file.suffix=='.so':file.chmod(0o755)
executables=list(destination.rglob('sd-cli'));assert len(executables)==1
subprocess.run([str(executables[0]),'--help'],check=True)
PY

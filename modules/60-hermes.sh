#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$ROOT/oracle/control.py" guard --disk-bytes 8000000000 --ram-bytes 4000000000
bash "$ROOT/modules/57-uv.sh"
source_path=$(python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(sys.argv[1]);lock=json.loads((root/'config/hermes.lock.json').read_text())
archive=root/'.oracle/downloads/hermes-agent-1.0.0.tar.gz';archive.parent.mkdir(parents=True,exist_ok=True)
if not archive.exists():
    temporary=archive.with_suffix('.gz.part')
    subprocess.run(['curl','--fail','--location','--proto','=https','--proto-redir','=https','--retry','3','--output',str(temporary),lock['source_archive']['url']],check=True)
    with temporary.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['source_archive']['sha256']
    temporary.replace(archive)
assert archive.stat().st_size==lock['source_archive']['bytes']
with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==lock['source_archive']['sha256']
source=root/'.oracle/sources'/('hermes-agent-'+lock['source_commit'])
if not source.exists():
    source.parent.mkdir(parents=True,exist_ok=True)
    with tarfile.open(archive) as tar:tar.extractall(source.parent,filter='data')
print(source)
PY
)
export UV_CACHE_DIR="$ROOT/.oracle/cache/uv"
export UV_PROJECT_ENVIRONMENT="$ROOT/.oracle/runtimes/hermes-1.0.0"
export HERMES_HOME="$ROOT/.oracle/hermes"
"$ROOT/.oracle/runtimes/uv/0.13.13/uv-x86_64-unknown-linux-gnu/uv" sync \
    --project "$source_path" --python /usr/bin/python3.14 --no-managed-python \
    --frozen --extra all --no-default-groups
"$UV_PROJECT_ENVIRONMENT/bin/hermes" --help

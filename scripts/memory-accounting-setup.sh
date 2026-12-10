#!/usr/bin/env bash
# Remove the erroneous aggregate RAM cap; never changes boot or firmware settings.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
case ${1:-} in --check) check_only=1 ;; '') check_only=0 ;; *) echo 'Usage: memory-accounting-setup.sh [--check]' >&2; exit 2 ;; esac
python3 - "$ROOT" "$check_only" <<'PY'
import datetime,os,pathlib,shutil,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]);check_only=sys.argv[2]=='1'
source=root/'config/systemd/oracle-ai.slice'
content=source.read_text()
with tempfile.TemporaryDirectory(prefix='oracle-memory-units-') as directory:
    unit=pathlib.Path(directory)/'oracle-ai.slice';unit.write_text(content)
    subprocess.run(['systemd-analyze','verify',str(unit)],check=True)
if check_only:
    print('Accounting-only slice passed verification; no live limits changed.')
    raise SystemExit(0)
assert os.geteuid()==0,'Applying root-owned systemd accounting requires sudo'
target=pathlib.Path('/etc/systemd/system/oracle-ai.slice')
if target.exists() and target.read_text()!=content:
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup=pathlib.Path('/var/lib/oracle/backups/memory-accounting')/stamp
    backup.mkdir(parents=True,mode=0o700)
    shutil.copy2(target,backup/'oracle-ai.slice')
    print('Prior slice configuration backed up: '+str(backup))
temporary=target.with_suffix('.slice.oracle-tmp');temporary.write_text(content);temporary.chmod(0o644);temporary.replace(target)
subprocess.run(['systemctl','daemon-reload'],check=True)
if subprocess.run(['systemctl','is-active','--quiet','oracle-ai.slice']).returncode==0:
    subprocess.run(['systemctl','set-property','--runtime','oracle-ai.slice','MemoryHigh=infinity','MemoryMax=infinity','MemorySwapMax=infinity'],check=True)
# Magnitude caches its detected memory domain at startup. Restart only its
# managed parent; other interfaces/network units remain running.
if subprocess.run(['systemctl','is-active','--quiet','oracle-gateway.service']).returncode==0:
    subprocess.run(['systemctl','restart','oracle-gateway.service'],check=True)
subprocess.run(['systemctl','show','oracle-ai.slice','-p','MemoryHigh','-p','MemoryMax','-p','MemorySwapMax','-p','MemoryCurrent'],check=True)
print('Aggregate artificial memory/swap limits removed. Real RAM admission and measurement remain required; no BIOS/TTM change or reboot performed.')
PY

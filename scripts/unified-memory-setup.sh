#!/usr/bin/env bash
# Stage the supported TTM ceiling; never changes firmware or reboots.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
action=${1:---plan}
case "$action" in --plan|--stage-for-bios-change|--rollback) ;; *) echo 'Usage: unified-memory-setup.sh [--plan|--stage-for-bios-change|--rollback]' >&2; exit 2 ;; esac
python3 - "$action" <<'PY'
import json,os,pathlib,shutil,subprocess,sys
action=sys.argv[1]
target=pathlib.Path('/etc/modprobe.d/90-oracle-unified-memory.conf')
if action=='--rollback':
    assert os.geteuid()==0,'Rollback requires sudo'
    if target.exists():
        assert target.read_text().startswith('# Oracle unified memory'), 'Refusing to remove an unrecognized file'
        target.unlink()
        subprocess.run(['update-initramfs','-u','-k',os.uname().release],check=True)
    print('Oracle TTM configuration removed. Firmware remains unchanged; reboot separately with approval.')
    raise SystemExit(0)
page=os.sysconf('SC_PAGE_SIZE')
assert page>0 and (96*1024**3)%page==0
memory={l.split(':')[0]:int(l.split()[1])*1024 for l in pathlib.Path('/proc/meminfo').read_text().splitlines()}
gpus=[]
for path in pathlib.Path('/sys/class/drm').glob('card[0-9]*/device'):
    try:
        if (path/'vendor').read_text().strip()=='0x1002' and (path/'device').read_text().strip()=='0x1586':
            gpus.append({'path':str(path),'vram_bytes':int((path/'mem_info_vram_total').read_text()),'gtt_bytes':int((path/'mem_info_gtt_total').read_text())})
    except OSError:pass
assert len(gpus)==1,'This profile is validated for one detected gfx1151/8060S only; other hardware needs its own measurements'
ceiling=96*1024**3
planned_uma=4*1024**3
recoverable=memory['MemTotal']+gpus[0]['vram_bytes']
assert recoverable-planned_uma-ceiling>=24_000_000_000,'96GiB ceiling plus 4GiB UMA cannot retain the 20GB reserve plus 4GB interfaces/OS on detected RAM'
pages=ceiling//page
content=f'# Oracle unified memory: dynamic mapping ceiling, not a reservation\noptions ttm pages_limit={pages}\n'
print(json.dumps({'dynamic_gpu_ceiling_gib':96,'dynamic_gpu_ceiling_bytes':ceiling,'page_size':page,'pages_limit':pages,'linux_total_bytes':memory['MemTotal'],'gpu':gpus[0],'bios_required':'4GiB fixed UMA as the initial conservative candidate; verify the offered BIOS setting before staging','planned_fixed_uma_gib':4,'operational_headroom_bytes':20_000_000_000,'concurrent_models_reduce_available_gpu_budget':True,'configuration_changed':action!='--plan'},indent=2))
print(content,end='')
if action=='--plan':raise SystemExit(0)
assert os.geteuid()==0,'Staging requires sudo and owner approval for the next BIOS boot'
conflicts=[]
for directory in ['/etc/modprobe.d','/etc/default/grub.d']:
    for path in pathlib.Path(directory).glob('*'):
        if path==target or not path.is_file():continue
        try:
            if any(s in path.read_text() for s in ['pages_limit=', 'amdgpu.gttsize=', 'amdgpu gttsize=']):conflicts.append(str(path))
        except (OSError,UnicodeError):pass
for path in [pathlib.Path('/etc/default/grub')]:
    if path.exists() and any(s in path.read_text() for s in ['ttm.pages_limit=', 'amdgpu.gttsize=']):conflicts.append(str(path))
assert not conflicts,'Review conflicting memory settings before staging: '+', '.join(conflicts)
if target.exists():assert target.read_text().startswith('# Oracle unified memory'),'Refusing to replace an unrecognized file'
kernel=os.uname().release
initrd=pathlib.Path('/boot')/('initrd.img-'+kernel)
original=initrd.with_name(initrd.name+'.oracle-before-memory')
assert initrd.is_file() and not initrd.is_symlink(),'Expected the current kernel initramfs'
if not original.exists():
    free=shutil.disk_usage('/boot').free
    assert free>3*initrd.stat().st_size,'Insufficient /boot space for backup and regeneration'
    shutil.copy2(initrd,original)
assert original.is_file() and not original.is_symlink(),'Invalid recovery image'
print('Original initramfs preserved at '+str(original))
target.write_text(content);target.chmod(0o644)
subprocess.run(['update-initramfs','-u','-k',os.uname().release],check=True)
print('Staged only. At the NEXT approved reboot, enter BIOS and reduce fixed UMA to the reviewed 4GiB candidate before booting Linux. No reboot was performed.')
print('After boot: run memory-report.py, reconfigure router/service memory budgets, and repeat HIP, Vulkan, GPU/CPU/NPU inference and concurrency tests.')
PY

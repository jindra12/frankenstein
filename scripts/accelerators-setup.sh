#!/usr/bin/env bash
# Root administrative phase, separate from model installation.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 ]] || { echo 'Run this script with sudo in the host terminal.' >&2; exit 3; }
target_user=${SUDO_USER:-}
[[ -n $target_user && $target_user != root ]] || { echo 'Run via sudo from the intended user account.' >&2; exit 3; }
phase=${1:-all}
[[ $phase == all || $phase == rocm || $phase == fastflowlm ]] || exit 2
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(uname -m) == x86_64 ]] || exit 3
[[ -e /dev/kfd && -e /dev/accel/accel0 ]] || { echo 'Required GPU/NPU devices absent.' >&2; exit 3; }
lspci -Dn | grep -q '1002:1586' || { echo 'No validated ROCm lock for detected GPU.' >&2; exit 3; }
umask 022
mkdir -p /var/cache/oracle/rocm /var/lib/oracle
# apt's downloader must be able to traverse and write its public package cache.
chmod 755 /var/cache/oracle
chown _apt:root /var/cache/oracle/rocm
chmod 755 /var/cache/oracle/rocm
exec 8>/var/lib/oracle/accelerators.lock
flock -n 8 || { echo 'Accelerator installation already running.' >&2; exit 3; }
exec > >(tee -a /var/lib/oracle/accelerators-setup.log) 2>&1
trap 'echo "Accelerator setup failed at line $LINENO; no final success recorded."' ERR
python3 - <<'PY'
import os
s=os.statvfs('/')
assert (s.f_bavail*s.f_frsize - 8_000_000_000)*5 >= s.f_blocks*s.f_frsize, '20% disk reserve would be violated'
PY
export DEBIAN_FRONTEND=noninteractive
if [[ $phase == all || $phase == rocm ]]; then
    key=/var/cache/oracle/rocm-signing.asc
    curl --fail --location --proto '=https' --proto-redir '=https' \
        https://repo.amd.com/rocm/packages-multi-arch/gpg/rocm.gpg -o "$key"
    printf '090a4bf906822c5eb450ae8024b728b9281f2fccb0304641eb75018e4ec6a6dd  %s\n' "$key" | sha256sum --check
    mkdir -p /etc/apt/keyrings
    gpg --batch --yes --dearmor --output /etc/apt/keyrings/oracle-amdrocm.gpg "$key"
    printf '%s\n' 'deb [arch=amd64 signed-by=/etc/apt/keyrings/oracle-amdrocm.gpg] https://repo.amd.com/rocm/packages-multi-arch/ubuntu2604 stable main' > /etc/apt/sources.list.d/oracle-rocm.list
    apt-get update
    python3 - "$ROOT/config/rocm-7.14.lock.json" <<'PY'
import hashlib,json,pathlib,subprocess,sys
lock=json.load(open(sys.argv[1]))
directory=pathlib.Path('/var/cache/oracle/rocm')
specifications=[]
preferences=[]
for p in lock['packages']:
    path=directory / pathlib.PurePosixPath(p['Filename']).name
    if not path.exists():
        subprocess.run(['apt-get','download',p['Package']+'='+p['Version']],cwd=directory,check=True)
    assert path.stat().st_size == int(p['Size']), path
    assert hashlib.file_digest(path.open('rb'),'sha256').hexdigest() == p['SHA256'], path
    specifications.append(p['Package']+'='+p['Version'])
    preferences.append('Package: '+p['Package']+'\nPin: version '+p['Version']+'\nPin-Priority: 1001\n')
# Include unconstrained host dependencies and development headers in the lock.
pathlib.Path('/etc/apt/preferences.d/oracle-rocm').write_text('\n'.join(preferences))
subprocess.run(['apt-get','-o','Dir::Cache::archives=/var/cache/oracle/rocm/',
                'install','-y','--allow-downgrades','--no-install-recommends',*specifications],check=True)
for p in lock['packages']:
    installed=subprocess.check_output(['dpkg-query','-W','-f=${Version}',p['Package']],text=True)
    assert installed==p['Version'], (p['Package'],installed)
PY
    runuser -u "$target_user" -- /opt/rocm/core-7.14/bin/rocminfo > /var/lib/oracle/rocminfo.txt
    grep -q gfx1151 /var/lib/oracle/rocminfo.txt
    [[ -f /opt/rocm/core-7.14/include/hip/hip_runtime.h ]]
    /opt/rocm/core-7.14/bin/hipcc --offload-arch=gfx1151 \
        -Wl,-rpath,/opt/rocm/core-7.14/lib "$ROOT/tests/hip-smoke.cpp" -o /var/cache/oracle/hip-smoke
    runuser -u "$target_user" -- /var/cache/oracle/hip-smoke
    date -u +%FT%TZ > /var/lib/oracle/rocm-kernel-validated-at
fi
if [[ $phase == all || $phase == fastflowlm ]]; then
    mkdir -p /etc/security/limits.d
    limits_file=/etc/security/limits.d/90-oracle-ai.conf
    if [[ -f $limits_file && ! -e /var/lib/oracle/original-ai-limits.conf ]]; then
        cp -a "$limits_file" /var/lib/oracle/original-ai-limits.conf
    fi
    printf '# XDNA2 / XRT pinned buffers\n@render soft memlock unlimited\n@render hard memlock unlimited\n' > "$limits_file"
    apt-get update
    apt-get install -y --no-install-recommends 'libxrt-npu2=1:2.21.75+dfsg-4'
    package=/var/cache/oracle/fastflowlm_1.0.15_ubuntu26.04_amd64.deb
    if [[ ! -f $package ]]; then
        curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 \
            https://github.com/ROCm/FastFlowLM/releases/download/v1.0.15/fastflowlm_1.0.15_ubuntu26.04_amd64.deb -o "$package"
    fi
    printf 'a8f01fb3e581bd99b5d726f51725384ea01e63a6498d61a7b5fe2dd44664023f  %s\n' "$package" | sha256sum --check
    apt-get install -y --no-install-recommends "$package"
    [[ $(dpkg-query -W -f='${Version}' fastflowlm) == 1.0.15 ]]
    runuser -u "$target_user" -- flm --version
    # Apply to this validation immediately; PAM limits cover future login sessions.
    prlimit --memlock=unlimited -- runuser -u "$target_user" -- flm validate
    date -u +%FT%TZ > /var/lib/oracle/flm-device-validated-at
fi
echo 'Requested accelerator phase passed its checks. NPU model inference is still unvalidated.'

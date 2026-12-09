#!/usr/bin/env bash
# Administrative phase: run from a real host terminal with sudo.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 ]] || { echo 'Run with sudo from a host terminal.' >&2; exit 3; }
expand=no
target_user=${SUDO_USER:-}
while [[ $# -gt 0 ]]; do
    case $1 in
        --expand-root) expand=yes; shift ;;
        --user) target_user=${2:?Missing user}; shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ -n $target_user && $target_user != root ]] || { echo 'Specify --user USER.' >&2; exit 2; }
id "$target_user" >/dev/null
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(uname -m) == x86_64 ]] || {
    echo 'This package lock is for Ubuntu 26.04 x86_64 only.' >&2; exit 3;
}
umask 077
mkdir -p /var/lib/oracle/backups
exec 8>/var/lib/oracle/system.lock
flock -n 8 || { echo 'Another system setup is running.' >&2; exit 3; }
exec > >(tee -a /var/lib/oracle/system-setup.log) 2>&1
trap 'echo "System phase failed at line $LINENO; inspect /var/lib/oracle/system-setup.log"' ERR
if [[ $expand == yes ]]; then
    root_source=$(findmnt -n -o SOURCE /)
    root_fs=$(findmnt -n -o FSTYPE /)
    [[ $root_fs == ext4 || $root_fs == xfs ]] || { echo 'Unsupported filesystem for automatic expansion.' >&2; exit 3; }
    vg=$(lvs --noheadings -o vg_name "$root_source" | xargs)
    [[ -n $vg && $vg != *' '* ]] || { echo 'Root is not an unambiguous LVM LV.' >&2; exit 3; }
    [[ -e /var/lib/oracle/backups/lvm-before.txt ]] || {
        pvs > /var/lib/oracle/backups/lvm-before.txt
        vgs >> /var/lib/oracle/backups/lvm-before.txt
        lvs >> /var/lib/oracle/backups/lvm-before.txt
        vgcfgbackup "$vg"
    }
    free_extents=$(vgs --noheadings -o vg_free_count "$vg" | xargs)
    [[ $free_extents =~ ^[0-9]+$ ]] || exit 3
    if (( free_extents > 0 )); then lvextend --resizefs -l +100%FREE "$root_source"; fi
fi
# Refuse a 64GiB allocation unless 20% remains free afterwards.
if [[ ! -e /swap-oracle ]]; then
    python3 - <<'PY'
import os
s = os.statvfs('/')
assert (s.f_bavail*s.f_frsize - 64*1024**3)*5 >= s.f_blocks*s.f_frsize, 'Insufficient space for swap with 20% free reserve'
PY
    [[ $(findmnt -n -o FSTYPE /) == ext4 || $(findmnt -n -o FSTYPE /) == xfs ]] || exit 3
    fallocate -l 64GiB /swap-oracle
    chmod 600 /swap-oracle
    mkswap /swap-oracle
fi
[[ $(stat -c %s /swap-oracle) == 68719476736 ]] || { echo 'Unexpected existing swap file size.' >&2; exit 3; }
[[ $(stat -c %U:%a /swap-oracle) == root:600 ]] || { echo 'Swap file must be root-owned mode 600.' >&2; exit 3; }
[[ $(blkid -p -s TYPE -o value /swap-oracle) == swap ]] || { echo 'Swap signature missing; existing file preserved.' >&2; exit 3; }
if ! swapon --noheadings --show=NAME | grep -Fxq /swap-oracle; then swapon /swap-oracle; fi
[[ -e /var/lib/oracle/backups/fstab ]] || cp -a /etc/fstab /var/lib/oracle/backups/fstab
if ! grep -Eq '^/swap-oracle[[:space:]]' /etc/fstab; then
    printf '\n/swap-oracle none swap sw,nofail,pri=-10 0 0 # oracle emergency\n' >> /etc/fstab
fi
sysctl_file=/etc/sysctl.d/90-oracle-memory.conf
if [[ -f $sysctl_file && ! -e /var/lib/oracle/backups/90-oracle-memory.conf ]]; then
    cp -a "$sysctl_file" /var/lib/oracle/backups/90-oracle-memory.conf
fi
printf '# Oracle of Prague: emergency swap, not model storage\nvm.swappiness=1\n' > "$sysctl_file"
sysctl -p "$sysctl_file"
export DEBIAN_FRONTEND=noninteractive
# Retain original capture privilege policy; do not grant nonroot packet capture.
printf 'wireshark-common wireshark-common/install-setuid boolean false\n' | debconf-set-selections
apt-get update
mapfile -t packages < "$ROOT/config/ubuntu-26.04.packages"
apt-get install -y --no-install-recommends "${packages[@]}"
for group in render video; do
    getent group "$group" >/dev/null
    usermod -aG "$group" "$target_user"
done
# Docker group membership is intentionally not granted: use sudo docker.
systemctl enable --now docker.service containerd.service
docker info >/dev/null
docker compose version
runuser -u "$target_user" -- vulkaninfo --summary
[[ $(sysctl -n vm.swappiness) == 1 ]]
swapon --show
findmnt --verify --tab-file /etc/fstab
dpkg-query -W -f='${Package}=${Version}\n' > /var/lib/oracle/packages-installed.txt
date -u +%FT%TZ > /var/lib/oracle/system-validated-at
chmod 644 /var/lib/oracle/system-validated-at
echo 'System checks passed. Start a new login session to receive render/video membership.'
echo 'ROCm userspace, FastFlowLM and actual inference remain separate validation steps.'

#!/usr/bin/env bash
# Root-owned systemd units run inference as the owner account, never as root.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
check_only=0
if [[ ${1:-} == --check ]]; then check_only=1; shift; fi
if [[ $check_only == 1 ]]; then
    target_user=$(id -un)
else
    [[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the intended owner account.' >&2; exit 3; }
    target_user=$SUDO_USER
fi
phase=${1:-all}
[[ $phase == all || $phase == gateway || $phase == private-network || $phase == opencode || $phase == hermes ]] || exit 2
python3 - "$ROOT" "$target_user" "$phase" "$check_only" <<'PY'
import os,pathlib,pwd,subprocess,sys,tempfile
root=pathlib.Path(sys.argv[1]);user=sys.argv[2];phase=sys.argv[3];check_only=sys.argv[4]=='1'
assert '\n' not in str(root) and '\r' not in str(root)
account=pwd.getpwnam(user)
home=pathlib.Path(account.pw_dir)
uid=account.pw_uid
services={'gateway':(root/'scripts/run-llama-swap.sh',10110),
          'private-network':(root/'scripts/run-private-network.sh',1055),
          'opencode':(root/'scripts/run-opencode.sh',4096),
          'hermes':(root/'scripts/run-hermes-gateway.sh',10120)}
selected=[name for name in services if name!='hermes' or (root/'.oracle/runtimes/hermes-1.0.0/bin/hermes').exists()] if phase=='all' else [phase]
for name in selected:
    unit=f'oracle-{name}.service'
    active=subprocess.run(['systemctl','is-active','--quiet',unit]).returncode==0
    occupied=subprocess.check_output(['ss','-H','-ltn',f'sport = :{services[name][1]}'],text=True).strip()
    if occupied and not active and not check_only:raise SystemExit(f'Port {services[name][1]} is already used by an unmanaged runtime; stop it before installing {unit}')
mem={line.split(':',1)[0]:int(line.split()[1])*1024 for line in pathlib.Path('/proc/meminfo').read_text().splitlines()}
current_path=pathlib.Path('/sys/fs/cgroup/oracle.slice/oracle-ai.slice/memory.current')
existing_charge=int(current_path.read_text()) if current_path.exists() else 0
budget=min(mem['MemAvailable']+existing_charge-20_000_000_000,mem['MemTotal']-24_000_000_000)
if budget<8_000_000_000:raise SystemExit('Not enough RAM for a protected AI service slice')
staging=tempfile.TemporaryDirectory(prefix='oracle-units-')
unit_root=pathlib.Path(staging.name)
slice_path=unit_root/'oracle-ai.slice'
slice_path.write_text('[Unit]\nDescription=Oracle AI memory accounting\n\n[Slice]\nMemoryAccounting=yes\nMemoryHigh='+str(budget)+'\nMemoryMax='+str(budget)+'\nMemorySwapMax=0\n')
def quote(value):return '"'+str(value).replace('\\','\\\\').replace('"','\\"').replace('%','%%')+'"'
for name in selected:
    executable=services[name][0]
    assert executable.is_file(),executable
    command=quote(executable)
    user_manager=(f'Requires=user@{uid}.service\nAfter=user@{uid}.service\n' if name=='gateway' else '')
    user_environment=(f'Environment=XDG_RUNTIME_DIR=/run/user/{uid}\nEnvironment=DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus\n' if name=='gateway' else '')
    content=f'''[Unit]
Description=Oracle {name} inference
{user_manager}After=network-online.target
Wants=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=3

[Service]
Type=simple
User={user}
{user_environment}SupplementaryGroups=render video
WorkingDirectory={str(root).replace('%','%%')}
ExecStart={command}
Restart=on-failure
RestartSec=10
TimeoutStopSec=45
LimitMEMLOCK=infinity
Slice=oracle-ai.slice
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=full
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
UMask=0077

[Install]
WantedBy=multi-user.target
'''
    unit_path=unit_root/f'oracle-{name}.service'
    unit_path.write_text(content)
subprocess.run(['systemd-analyze','verify',*[str(p) for p in unit_root.iterdir()]],check=True)
if check_only:
    print('Generated units passed systemd-analyze verify; system configuration unchanged.')
    raise SystemExit(0)
if 'gateway' in selected:
    subprocess.run(['runuser','-u',user,'--',str(root/'scripts/run-llama-swap.sh'),'-validate'],check=True)
    import shutil
    backup=pathlib.Path('/var/lib/oracle/backups/pre-llama-swap')
    backup.mkdir(parents=True,exist_ok=True,mode=0o700)
    for unit in ['oracle-gateway.service','oracle-magnitude.service','oracle-minicpm5.service','oracle-gpt-oss.service','oracle-embeddings.service']:
        source=pathlib.Path('/etc/systemd/system')/unit
        if source.exists() and not (backup/unit).exists():shutil.copy2(source,backup/unit)
for path in unit_root.iterdir():
    destination=pathlib.Path('/etc/systemd/system')/path.name
    temporary=destination.with_suffix(destination.suffix+'.oracle-tmp')
    temporary.write_text(path.read_text())
    temporary.chmod(0o644)
    temporary.replace(destination)
# Let the owner/scheduler manage only these dedicated services, never arbitrary
# system units or unit-file installation. Protected units still run as the owner.
import json
allowed=[f'oracle-{name}.service' for name in services]+['oracle-webui.service']
policy='''polkit.addRule(function(action, subject) {
  var units = %s;
  var verbs = ["start", "stop", "restart"];
  if (subject.user === %s && action.id === "org.freedesktop.systemd1.manage-units" &&
      units.indexOf(action.lookup("unit")) >= 0 && verbs.indexOf(action.lookup("verb")) >= 0) {
    return polkit.Result.YES;
  }
});
''' % (json.dumps(allowed),json.dumps(user))
policy_path=pathlib.Path('/etc/polkit-1/rules.d/49-oracle-services.rules')
policy_path.write_text(policy);policy_path.chmod(0o644)
if 'gateway' in selected:
    # Magnitude consults its user service manager even in foreground mode.
    # Linger makes that manager available on boot without an interactive login.
    subprocess.run(['loginctl','enable-linger',user],check=True)
if 'gateway' in selected:
    subprocess.run(['systemctl','stop','oracle-gateway.service'],check=True)
    for legacy in ['magnitude','minicpm5','gpt-oss','embeddings']:
        unit='oracle-'+legacy+'.service'
        if pathlib.Path('/etc/systemd/system',unit).exists():
            subprocess.run(['systemctl','disable','--now',unit],check=True)
subprocess.run(['systemctl','daemon-reload'],check=True)
for name in selected:
    if subprocess.run(['systemctl','is-failed','--quiet',f'oracle-{name}.service']).returncode==0:
        subprocess.run(['systemctl','reset-failed',f'oracle-{name}.service'],check=True)
    subprocess.run(['systemctl','enable','--now',f'oracle-{name}.service'],check=True)
    subprocess.run(['systemctl','is-active','--quiet',f'oracle-{name}.service'],check=True)
print('Systemd units installed and enabled. A running process is not proof of model readiness.')
PY

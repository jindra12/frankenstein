#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the intended owner account.' >&2; exit 3; }
runuser -u "$SUDO_USER" -- python3 "$ROOT/scripts/prepare-webui.py"
python3 - "$ROOT" "$SUDO_USER" <<'PY'
import json,os,pathlib,pwd,shutil,subprocess,sys
root=pathlib.Path(sys.argv[1]);user=pwd.getpwnam(sys.argv[2])
lock=json.loads((root/'config/open-webui.lock.json').read_text())
data=root/'.oracle/webui-data'
assert not data.is_symlink() and data.stat().st_uid==user.pw_uid
config=json.loads((root/'config/compose.webui.json').read_text())
service=config['services']['open-webui']
service['image']=lock['image'];service['user']=f'{user.pw_uid}:{user.pw_gid}'
service['volumes']=[str(data)+':/app/backend/data']
directory=pathlib.Path('/etc/oracle');directory.mkdir(mode=0o755,exist_ok=True)
os.umask(0o077)
shutil.copyfile(root/'.oracle/secrets/webui.env',directory/'webui.env')
os.chmod(directory/'webui.env',0o600)
compose=directory/'compose.webui.json'
compose.write_text(json.dumps(config,indent=2)+'\n')
subprocess.run(['docker','compose','-f',str(compose),'config','--quiet'],check=True)
driver=subprocess.check_output(['docker','info','--format','{{.CgroupDriver}}'],text=True).strip()
assert driver=='systemd','Shared resource slice requires Docker systemd cgroups'
subprocess.run(['docker','pull',lock['image']],check=True)
digests=json.loads(subprocess.check_output(['docker','image','inspect','--format','{{json .RepoDigests}}',lock['image']],text=True))
assert lock['image'] in digests,'Image digest mismatch'
unit=pathlib.Path('/etc/systemd/system/oracle-webui.service')
unit.write_text('''[Unit]
Description=Oracle private web chat
Requires=docker.service
After=docker.service network-online.target oracle-gateway.service
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/docker compose -p oracle-webui -f /etc/oracle/compose.webui.json up -d --wait --wait-timeout 240
ExecStop=/usr/bin/docker compose -p oracle-webui -f /etc/oracle/compose.webui.json stop
TimeoutStartSec=300
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
''')
subprocess.run(['systemd-analyze','verify',str(unit)],check=True)
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','enable','--now','oracle-webui.service'],check=True)
subprocess.run(['docker','compose','-p','oracle-webui','-f',str(compose),'ps'],check=True)
PY
curl --fail --silent --show-error --max-time 10 http://127.0.0.1:3000/health
echo 'Open WebUI is healthy on loopback. Owner account creation and private HTTPS checks remain.'

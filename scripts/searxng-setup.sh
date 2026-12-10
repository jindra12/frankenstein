#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $EUID == 0 && -n ${SUDO_USER:-} && $SUDO_USER != root ]] || { echo 'Run via sudo from the intended owner account.' >&2; exit 3; }
refresh_webui=1
if [[ ${1:-} == --no-webui ]]; then refresh_webui=0; fi
python3 - "$ROOT" "$SUDO_USER" <<'PY'
import json,os,pathlib,re,secrets,subprocess,sys
root=pathlib.Path(sys.argv[1]);user=sys.argv[2];os.umask(0o077)
lock=json.loads((root/'config/searxng.lock.json').read_text());image=lock['image']
subprocess.run(['docker','pull',image],check=True)
digests=json.loads(subprocess.check_output(['docker','image','inspect','--format','{{json .RepoDigests}}',image],text=True));assert image in digests
identity=subprocess.check_output(['docker','run','--rm','--network','none','--entrypoint','id',image,'searxng'],text=True)
uid=int(re.search(r'uid=(\d+)',identity)[1]);gid=int(re.search(r'gid=(\d+)',identity)[1]);assert uid!=0
state=pathlib.Path('/var/lib/oracle/searxng')
for directory in [state,state/'config',state/'cache']:
    directory.mkdir(parents=True,exist_ok=True);os.chown(directory,uid,gid);directory.chmod(0o750)
key=state/'secret-key'
if not key.exists():key.write_text(secrets.token_hex(32)+'\n')
key.chmod(0o600)
settings={'use_default_settings':True,'general':{'debug':False,'instance_name':'Oracle private search'},'server':{'secret_key':key.read_text().strip(),'port':8080,'bind_address':'0.0.0.0','limiter':False,'image_proxy':False},'search':{'formats':['html','json']},'outgoing':{'request_timeout':6,'max_request_timeout':12}}
settings_path=state/'config/settings.yml';settings_path.write_text(json.dumps(settings,indent=2)+'\n');os.chown(settings_path,uid,gid);settings_path.chmod(0o600)
compose={'services':{'searxng':{'image':image,'container_name':'oracle-searxng','user':f'{uid}:{gid}','restart':'unless-stopped','ports':['127.0.0.1:8888:8080'],'volumes':[str(state/'config')+':/etc/searxng:ro',str(state/'cache')+':/var/cache/searxng'],'environment':{'FORCE_OWNERSHIP':'false'},'cgroup_parent':'oracle-ai.slice','mem_limit':'768m','cpus':2,'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],'logging':{'driver':'json-file','options':{'max-size':'10m','max-file':'3'}}}}}
directory=pathlib.Path('/etc/oracle');directory.mkdir(exist_ok=True,mode=0o755)
path=directory/'compose.searxng.json';path.write_text(json.dumps(compose,indent=2)+'\n')
subprocess.run(['docker','compose','-p','oracle-search','-f',str(path),'config','--quiet'],check=True)
unit=pathlib.Path('/etc/systemd/system/oracle-search.service')
unit.write_text('''[Unit]
Description=Oracle private SearXNG search
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/docker compose -p oracle-search -f /etc/oracle/compose.searxng.json up -d
ExecStop=/usr/bin/docker compose -p oracle-search -f /etc/oracle/compose.searxng.json stop
TimeoutStartSec=180
TimeoutStopSec=45

[Install]
WantedBy=multi-user.target
''');unit.chmod(0o644)
subprocess.run(['systemd-analyze','verify',str(unit)],check=True)
policy=pathlib.Path('/etc/polkit-1/rules.d/49-oracle-search.rules')
policy.write_text('polkit.addRule(function(action, subject) { if (subject.user === '+json.dumps(user)+' && action.id === \"org.freedesktop.systemd1.manage-units\" && action.lookup(\"unit\") === \"oracle-search.service\" && [\"start\",\"stop\",\"restart\"].indexOf(action.lookup(\"verb\")) >= 0) return polkit.Result.YES; });\n')
policy.chmod(0o644)
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','enable','--now','oracle-search.service'],check=True)
subprocess.run(['docker','compose','-p','oracle-search','-f',str(path),'up','-d'],check=True)
print('Pinned nonroot SearXNG started on loopback; actual search verification follows.')
PY
for attempt in {1..30}; do
    if curl --fail --silent --show-error --max-time 10 http://127.0.0.1:8888/ -o /dev/null; then break; fi
    sleep 2
done
runuser -u "$SUDO_USER" -- python3 "$ROOT/scripts/validate-search.py"
runuser -u "$SUDO_USER" -- python3 "$ROOT/scripts/configure-webui-search.py"
if [[ $refresh_webui == 1 && -f /etc/systemd/system/oracle-webui.service ]]; then "$ROOT/scripts/webui-setup.sh"; fi

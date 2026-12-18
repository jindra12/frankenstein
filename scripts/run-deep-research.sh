#!/usr/bin/env bash
# Thin native Copilot launcher: research-only settings, shared provider/MCP config.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
export ORACLE_RESEARCH_HOME="$ROOT/.oracle/copilot-deep-research"
python3 - "$ROOT" "$ORACLE_RESEARCH_HOME" <<'PY'
import json,os,sys
from pathlib import Path
root,profile=map(Path,sys.argv[1:]);owner=Path.home()/'.copilot'
os.umask(0o077);profile.mkdir(parents=True,exist_ok=True)
settings=json.loads((owner/'settings.json').read_text())
override=json.loads((root/'config/deep-research.settings.json').read_text())
settings.update(model=override['model'],effortLevel=override['effortLevel'])
settings.setdefault('subagents',{}).setdefault('agents',{}).update(override['subagents']['agents'])
(profile/'settings.json').write_text(json.dumps(settings,indent=2)+'\n')
for name in ['providers.json','mcp-config.json','skills','agents','copilot-instructions.md','instructions']:
 source=owner/name;target=profile/name
 if source.exists() and not target.exists():target.symlink_to(source,target_is_directory=source.is_dir())
PY
export COPILOT_HOME="$ORACLE_RESEARCH_HOME"
exec copilot --model oracle/qwen4-deep --reasoning-effort max "$@"

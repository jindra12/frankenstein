#!/usr/bin/env python3
"""Install reviewed text-only skills using native WebUI skill APIs."""
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from oracle.webui_admin import request

existing = {s['id']: s for s in request(root, '/api/v1/skills/')}
installed = []
for path in sorted((root / 'config/webui-skills').glob('*.md')):
    content = path.read_text()
    frontmatter = content.split('---', 2)[1]
    fields = dict(line.split(': ', 1) for line in frontmatter.strip().splitlines())
    identifier = path.stem
    payload = {'id': identifier, 'name': fields['name'], 'description': fields['description'],
               'content': content, 'is_active': True, 'meta': {'tags': ['oracle', 'reviewed']}}
    if identifier in existing:
        old = request(root, '/api/v1/skills/id/' + identifier)
        if old['content'] != content or not old['is_active']:
            backup = root / '.oracle/backups/webui-skills' / (identifier + '.json')
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                backup.write_text(json.dumps(old, indent=2) + '\n')
            payload['expected_version_id'] = old['version_id']
            request(root, '/api/v1/skills/id/' + identifier + '/update', payload)
    else:
        request(root, '/api/v1/skills/create', payload)
    saved = request(root, '/api/v1/skills/id/' + identifier)
    assert saved['content'] == content and saved['is_active']
    installed.append(identifier)
report = {'passed': True, 'installed_skills': installed, 'format': 'Native WebUI text-only skills',
          'scope': 'API creation/readback; actual model skill loading checked separately'}
(root / '.oracle/benchmarks/webui-skills.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))

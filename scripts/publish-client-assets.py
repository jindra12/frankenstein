#!/usr/bin/env python3
"""Publish client files after Open WebUI initializes its static directory."""
from pathlib import Path
import shutil
import sys

root = Path(sys.argv[1]).resolve()
destination = root / '.oracle/webui-data/static'
destination.mkdir(parents=True, exist_ok=True)
for source in (
    root / 'config/opencode-client.json',
    root / 'config/opencode-well-known.json',
    root / 'scripts/copilot-client-setup.sh',
    root / 'scripts/browser-ai-setup.sh',
    root / 'config/copilot-instructions/oracle-rag.instructions.md',
    root / 'config/copilot-instructions/deep-research.instructions.md',
    (root / '.github/skills/deep-research/SKILL.md', 'deep-research-SKILL.md'),
):
    if isinstance(source, tuple):
        source, name = source
    else:
        name = source.name
    target = destination / name
    shutil.copyfile(source, target)
    target.chmod(0o644)
print('Client setup assets published after WebUI static initialization.')

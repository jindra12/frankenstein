#!/usr/bin/env python3
"""Assemble config/webui-tools/oracle_models.py from config/webui-tools/parts/*.py.

The tool source grew past comfortable single-file size; parts are numbered and
concatenated in sort order. Run this after editing any part, before deploying."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parts_dir = root / 'config/webui-tools/parts'
out = root / 'config/webui-tools/oracle_models.py'

ORDER = ['header', 'comfy-helpers', 'media-helpers', 'chat-specialists',
         'comfy-chat-tools', 'tools-audio-video', 'video-clip-ops',
         'video-upscale-sfx', 'sound-effects', 'video-i2v-gen']
by_name = {p.stem: p for p in parts_dir.glob('*.py')}
missing = [n for n in ORDER if n not in by_name]
extra = [k for k in by_name if k not in ORDER]
if missing or extra:
    raise SystemExit(f'parts mismatch: missing={missing} unlisted={extra}')
parts = [by_name[n] for n in ORDER]
if not parts:
    raise SystemExit('no parts found')
text = ''.join(p.read_text() for p in parts)
if not text.endswith('\n'):
    text += '\n'
banner = ('# GENERATED FILE - DO NOT EDIT.\n'
          '# Built by scripts/build-webui-tool.py from config/webui-tools/parts/*.py\n'
          '# (ordered by the PART ORDER list in that script). Edit the parts and rebuild:\n'
          '#   python3 scripts/build-webui-tool.py\n')
out.write_text(banner + text)
compile(banner + text, str(out), 'exec')
print(f'built {out.name} from {len(parts)} parts ({len(text.splitlines())} lines)')
#!/usr/bin/env python3
"""Repair OpenCode's private snapshot object format using standard Git commands."""
from datetime import datetime,timezone
from pathlib import Path
import shutil
import subprocess

root=Path(__file__).resolve().parents[1]
state=root/'.oracle/opencode'
expected=subprocess.check_output(['git','-C',str(root),'rev-parse','--show-object-format'],text=True).strip()
for config in (state/'data/opencode/snapshot').glob('*/*/config'):
    directory=config.parent
    def setting(key):
        p=subprocess.run(['git','--git-dir',str(directory),'config','--get',key],capture_output=True,text=True)
        return p.stdout.strip()
    if setting('core.worktree')!=str(root):continue
    actual=subprocess.check_output(['git','--git-dir',str(directory),'rev-parse','--show-object-format'],text=True).strip()
    if actual==expected:continue
    backup=state/'backups'/('snapshot-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    backup.parent.mkdir(parents=True,exist_ok=True)
    directory.rename(backup)
    subprocess.run(['git','init','--bare','--object-format='+expected,str(directory)],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','--git-dir',str(directory),'config','core.bare','false'],check=True)
    subprocess.run(['git','--git-dir',str(directory),'config','core.worktree',str(root)],check=True)
    for relative in ['info/exclude','objects/info/alternates']:
        source=backup/relative
        if source.exists():
            target=directory/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    print(f'Repaired private OpenCode snapshot format: {actual} -> {expected}; prior cache preserved.')

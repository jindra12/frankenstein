#!/usr/bin/env python3
"""Scheduled agent tasks with email delivery (all times Europe/Prague local).

Registry: ~/frankenstein/config/brief-tasks.json
Cron hook: */10 * * * * ... brief-tasks.py dispatch   (TZ handled internally)

Subcommands (console + WebUI bridge + this CLI all share one backend):
    add    "Name" --at HH:MM --topic "what to research/do" [--id slug]
    list
    edit   <id> [--at HH:MM] [--topic "..."] [--disabled] [--enabled]
    remove <id>
    run    <id> [--force]        # execute now (default: skip if already run today)
    dispatch                      # cron entry: run everything due
Each completed task emails its full brief to jindra12.underdark@gmail.com
(and archives it under ~/downloads/briefs/). Failures email too — silence means ok.
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo('Europe/Prague')
ROOT = Path('/home/jan/frankenstein')
REGISTRY = ROOT / 'config' / 'brief-tasks.json'
BRIEFS = Path.home() / 'downloads' / 'briefs'
OWNER_MAIL = 'jindra12.underdark@gmail.com'
BRIEF_PROMPT = """You are a scheduled morning worker. Topic: {topic}

Do the work thoroughly (web/GitHub research via your own tools; for MiroThinker
synthesis use /home/jan/frankenstein/scripts/oracle-research.py "<question>" —
never hit its raw completions endpoint). Write the complete brief to
{outpath} as markdown. Then print the full brief text as your final output."""


def _load():
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text())
    return {'tasks': []}


def _save(data):
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(data, indent=2) + '\n')


def _find(data, tid):
    for t in data['tasks']:
        if t['id'] == tid:
            return t
    sys.exit(f'no task with id {tid}')


def _now():
    return datetime.now(TZ)


def _today_key(t):
    return f"{t['id']}:{_now():%Y-%m-%d}"


def _last_run_marker(t):
    BRIEFS.mkdir(parents=True, exist_ok=True)
    return BRIEFS / '.lastrun' / _today_key(t)


def _mail(subject, body):
    p = subprocess.run(['/home/jan/frankenstein/scripts/mail-send.sh', OWNER_MAIL, subject, '-'],
                       input=body, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        print('mail failed:', p.stderr[-200:], file=sys.stderr)


def execute(t, force=False):
    marker = _last_run_marker(t)
    marker.parent.mkdir(parents=True, exist_ok=True)
    if marker.exists() and not force:
        return
    marker.touch()
    BRIEFS.mkdir(parents=True, exist_ok=True)
    outpath = BRIEFS / f"{_now():%Y-%m-%d}-{t['id']}.md"
    prompt = BRIEF_PROMPT.format(topic=t['topic'], outpath=outpath)
    env = {**os.environ,
           'COPILOT_PROVIDER_BASE_URL': 'http://127.0.0.1:10110/v1',
           'COPILOT_MODEL': os.environ.get('BRIEF_MODEL', 'qwen4')}
    try:
        p = subprocess.run(['/home/jan/.local/bin/copilot', '-p', prompt,
                            '--model', os.environ.get('BRIEF_MODEL', 'qwen4'), '--allow-all'],
                           capture_output=True, text=True, timeout=3600, cwd=str(ROOT), env=env)
        out = (p.stdout or '').strip()
        if p.returncode != 0 or not out:
            raise RuntimeError(f"rc={p.returncode} {(p.stderr or '')[-400:]}")
    except Exception as exc:
        _mail(f"[brief-tasks] FAILED: {t['name']}", str(exc))
        return
    _mail(f"[brief-tasks] {t['name']} {_now():%Y-%m-%d}", out)
    print(f"executed {t['id']} -> {outpath}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('add'); a.add_argument('name'); a.add_argument('--at', required=True)
    a.add_argument('--topic', required=True); a.add_argument('--id', default='')
    sub.add_parser('list')
    e = sub.add_parser('edit'); e.add_argument('id'); e.add_argument('--at'); e.add_argument('--topic')
    e.add_argument('--disabled', action='store_true'); e.add_argument('--enabled', action='store_true')
    r = sub.add_parser('remove'); r.add_argument('id')
    rn = sub.add_parser('run'); rn.add_argument('id'); rn.add_argument('--force', action='store_true')
    sub.add_parser('dispatch')
    args = ap.parse_args(argv)
    data = _load()
    lock = open(BRIEFS.parent / '.brief-tasks.lock', 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)

    if args.cmd == 'add':
        tid = args.id or args.name.lower().replace(' ', '-')[:40]
        if any(t['id'] == tid for t in data['tasks']):
            sys.exit(f'id {tid} exists')
        data['tasks'].append({'id': tid, 'name': args.name, 'at': args.at,
                              'topic': args.topic, 'disabled': False})
        _save(data)
        print(f"added {tid} daily at {args.at} ({_now():%Z})")
    elif args.cmd == 'list':
        if not data['tasks']:
            print('(no scheduled tasks)')
        for t in data['tasks']:
            state = ' [disabled]' if t.get('disabled') else ''
            ran = ' (ran today)' if _last_run_marker(t).exists() else ''
            print(f"{t['id']:<24} daily {t['at']} {state}{ran}  {t['topic'][:60]}")
    elif args.cmd == 'edit':
        t = _find(data, args.id)
        if args.at: t['at'] = args.at
        if args.topic: t['topic'] = args.topic
        if args.disabled: t['disabled'] = True
        if args.enabled: t['disabled'] = False
        _save(data)
        print(f"updated {t['id']}: {t['at']} disabled={t.get('disabled', False)}")
    elif args.cmd == 'remove':
        t = _find(data, args.id)
        data['tasks'].remove(t)
        _save(data)
        print(f"removed {t['id']}")
    elif args.cmd == 'run':
        execute(_find(data, args.id), force=args.force)
    elif args.cmd == 'dispatch':
        now = _now()
        for t in data['tasks']:
            if t.get('disabled'):
                continue
            hh, mm = map(int, t['at'].split(':'))
            target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            # Run when due within the last 15 minutes (cron fires every 10).
            if 0 <= (now - target).total_seconds() <= 900:
                execute(t)


if __name__ == '__main__':
    main()
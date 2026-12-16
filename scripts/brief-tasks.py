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
never hit its raw completions endpoint). Write the brief to {outpath} as clean
markdown, written for a busy human reader, not a log dump:
- Open with a 3-5 bullet "Top highlights" TL;DR.
- Then short themed sections (releases, models/research, things worth attention).
- Prose over bullet-spam; explain WHY each item matters to the reader.
- NO machine telemetry, no serving-state dumps, no internal choreography.
- One page max. Then print the full markdown as your final output.

Newsletter formatting you may use in the markdown (rendered specially):
- Source links: under each section (or at the end) write lines like
  - [Hugging Face](https://huggingface.co/some/page)
  These become tappable source cards with the label prominent.
- Images: a standalone line ![short label](direct-image-url) floats a thumbnail
  beside the text. Prefer stable direct images, e.g. project avatars like
  https://github.com/ggml-org.png or release banner assets — never search pages.
- Bold key terms; keep paragraphs short."""


def _esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _inline(s):
    import re as _re
    s = _esc(s)
    s = _re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = _re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = _re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',
                r'<a href="\2" style="color:#4f46e5;text-decoration:none;">\1</a>', s)
    return s


_A = 'style="color:#4f46e5;text-decoration:none;"'


def md_to_newsletter(md, date_str):
    """Render the brief markdown into a self-contained HTML newsletter."""
    import re as _re
    from urllib.parse import urlparse
    html_parts, para, items = [], [], []
    in_sources = False

    def flush_para():
        if para:
            html_parts.append('<p>' + '<br>'.join(_inline(x) for x in para) + '</p>')
            para.clear()

    def source_card(line):
        m = _re.match(r'^-?\s*\[([^\]]+)\]\((https?://[^)]+)\)\s*[-:]?\s*(.*)$', line.strip())
        if m:
            label, url, note = m.group(1), m.group(2), m.group(3)
            host = urlparse(url).netloc
        else:
            m2 = _re.search(r'(https?://\S+)', line)
            if not m2:
                return None
            url = m2.group(1).rstrip(')'); host = urlparse(url).netloc; label = host
            note = _re.sub(r'https?://\S+', '', line).strip(' -:')
        return (f'<div style="margin:6px 0;padding:8px 12px;background:#f6f6fb;border-radius:8px;">'
                f'<a href="{url}" {_A} style="font-weight:600;">{_esc(label)}</a>'
                f'<div style="font-size:12px;color:#888;">{host}'
                + (f' &middot; {_esc(note)}' if note else '') + '</div></div>')

    def flush_list():
        nonlocal in_sources
        if not items:
            return
        if in_sources:
            cards = [source_card(x) for x in items]
            html_parts.extend(c for c in cards if c)
        else:
            html_parts.append('<ul>' + ''.join('<li>' + _inline(x) + '</li>' for x in items) + '</ul>')
        items.clear()

    for raw in md.splitlines():
        line = raw.rstrip()
        img = _re.match(r'^!\[([^\]]*)\]\((https?://[^)]+)\)\s*$', line.strip())
        if img:
            flush_para(); flush_list()
            html_parts.append(
                f'<img src="{img.group(2)}" alt="{_esc(img.group(1))}" width="96" '
                'style="float:right;width:96px;border-radius:10px;margin:0 0 10px 16px;">')
            continue
        if line.startswith('- '):
            flush_para(); items.append(line[2:]); continue
        flush_list()
        if not line.strip() or line.strip() == '---':
            flush_para(); continue
        m = _re.match(r'^(#{1,4})\s+(.*)$', line)
        if m:
            flush_para()
            title = m.group(2)
            in_sources = 'source' in title.lower()
            lvl = min(len(m.group(1)) + 1, 4)  # h1 title added separately
            html_parts.append(f'<h{lvl}>{_inline(title)}</h{lvl}>')
        elif line.strip().lstrip('*').lower().startswith(('sources', 'source links')):
            flush_para(); in_sources = True
            import re as _re2
            cards = _re2.findall(r'\[([^\]]+)\]\((https?://[^)]+)\)', line)
            if cards:  # inline "*Sources:* [a](u) · [b](u)" form -> cards directly
                from urllib.parse import urlparse as _up
                html_parts.extend(
                    f'<div style="margin:6px 0;padding:8px 12px;background:#f6f6fb;border-radius:8px;">'
                    f'<a href="{u}" {_A} style="font-weight:600;">{_esc(l)}</a>'
                    f'<div style="font-size:12px;color:#888;">{_up(u).netloc}</div></div>'
                    for l, u in cards)
        else:
            para.append(line)
    flush_para(); flush_list()
    body = '\n'.join(html_parts) + '<div style="clear:both;"></div>'
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f4f4f7;">
<div style="max-width:640px;margin:0 auto;background:#ffffff;font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#222;line-height:1.55;">
<div style="background:#1a1a2e;color:#fff;padding:20px 28px;">
<h1 style="margin:0;font-size:22px;font-weight:600;">Morning Brief</h1>
<div style="opacity:.75;font-size:13px;margin-top:4px;">{date_str} &middot; Oracle of Prague</div></div>
<div style="padding:20px 28px;font-size:15px;">
{body}
<div style="margin-top:24px;padding-top:12px;border-top:1px solid #e5e5ea;font-size:12px;color:#999;">Sent by frankenstein@oracle-prague &middot; automated daily brief</div>
</div></div></body></html>"""


def _mail_multipart(subject, md_body):
    import uuid
    from datetime import datetime as _dt
    boundary = f'alt-{uuid.uuid4().hex}'
    date_str = _dt.now(TZ).strftime('%A, %B %d %Y')
    msg = (f'To: {OWNER_MAIL}\nFrom: frankenstein@oracle-prague.tail07fa76.ts.net\n'
           f'Subject: {subject}\nMIME-Version: 1.0\n'
           f'Content-Type: multipart/alternative; boundary="{boundary}"\n\n'
           f'--{boundary}\nContent-Type: text/plain; charset=utf-8\n\n{md_body}\n\n'
           f'--{boundary}\nContent-Type: text/html; charset=utf-8\n\n{md_to_newsletter(md_body, date_str)}\n'
           f'--{boundary}--\n')
    p = subprocess.run(['/usr/sbin/sendmail', '-t'], input=msg, capture_output=True, text=True, timeout=60)
    return p.returncode == 0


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
    # Prefer the written file (clean markdown) over stdout, which carries the
    # worker's raw tool trace ($ Shell..., edit markers).
    try:
        body = outpath.read_text().strip()
    except OSError:
        import re as _re
        body = '\n'.join(l for l in out.splitlines()
                         if not _re.match(r'^(\$ |✗|└|MD Edit|Changes|AI Credits|Resume|\s*$)', l)).strip()
    if not body:
        raise RuntimeError('empty brief body')
    if not _mail_multipart(f"[brief-tasks] {t['name']} {_now():%Y-%m-%d}", body):
        _mail(f"[brief-tasks] {t['name']} {_now():%Y-%m-%d}", body)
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
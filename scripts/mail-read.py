#!/usr/bin/env python3
"""Read local Maildir mail for frankenstein@oracle-prague.tail07fa76.ts.net.

Usage:
    mail-read.py list [--unread]     # list messages (default: all, --unread = new/ only)
    mail-read.py show <id>           # print one message (decoded text body)
Ids are the basename shown by `list` (stable within cur/new moves).
Stdlib only; works from any session on this box.
"""
import email
import sys
from email.header import decode_header, make_header
from pathlib import Path

MAILDIR = Path.home() / 'Maildir' / 'virtual' / 'frankenstein'


def _msgs(unread_only=False):
    folders = ['new'] if unread_only else ['new', 'cur']
    out = []
    for f in folders:
        d = MAILDIR / f
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir(), key=lambda x: x.stat().st_mtime):
            if p.is_file() and not p.name.startswith('.'):
                out.append((f, p))
    return out


def _hdr(msg, name):
    v = msg.get(name, '')
    try:
        return str(make_header(decode_header(v)))
    except Exception:
        return v


def _body(msg):
    if msg.is_multipart():
        parts = [p for p in msg.walk() if p.get_content_type() == 'text/plain']
    else:
        parts = [msg]
    chunks = []
    for p in parts:
        raw = p.get_payload(decode=True) or b''
        chunks.append(raw.decode(p.get_content_charset() or 'utf-8', 'replace'))
    return '\n'.join(chunks).strip()


def main(argv):
    if not argv or argv[0] == 'list':
        unread = '--unread' in argv
        rows = _msgs(unread)
        if not rows:
            print('(no mail)')
            return 0
        for i, (folder, p) in enumerate(rows):
            with open(p, 'rb') as fh:
                msg = email.message_from_bytes(fh.read())
            flag = 'NEW ' if folder == 'new' else '    '
            import datetime as dt
            ts = dt.datetime.fromtimestamp(p.stat().st_mtime).strftime('%m-%d %H:%M')
            print(f'{i:>3} {flag}{ts}  {_hdr(msg, "From")[:40]:<42} {_hdr(msg, "Subject")[:60]}')
        return 0
    if argv[0] == 'show':
        rows = _msgs()
        idx = int(argv[1])
        folder, p = rows[idx]
        with open(p, 'rb') as fh:
            msg = email.message_from_bytes(fh.read())
        print(f'From: {_hdr(msg, "From")}\nTo: {_hdr(msg, "To")}\nDate: {_hdr(msg, "Date")}')
        print(f'Subject: {_hdr(msg, "Subject")}\n---')
        print(_body(msg))
        if folder == 'cur':
            pass  # leave in place; id space stays stable for the session
        return 0
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
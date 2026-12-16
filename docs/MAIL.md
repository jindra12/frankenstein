# Local mail server (2026-12-16, module 93-mail)

Fully-local Postfix MTA for agent notifications and mail processing. No external
delivery: `tail07fa76.ts.net` is MagicDNS, not a real MX domain.

- Address: **frankenstein@oracle-prague.tail07fa76.ts.net**
- Listens on `127.0.0.1:25` and the Tailscale IP (`100.110.252.8:25`) — any tailnet
  node can deliver SMTP straight to the box; no MX records needed locally.
- Storage: Maildir at `~/Maildir/virtual/frankenstein/{new,cur,tmp}` (owned by jan).
- Boot-enabled via systemd `postfix.service`.
- Tooling (stdlib-only, callable from any session):
  - `scripts/mail-send.sh <to> <subject> [body-file|-]` — send/inject local mail.
  - `scripts/mail-read.py list [--unread] | show <id>` — list/read received mail.
- Install: `./install.sh mail` (module 93-mail → scripts/mail-service-setup.sh;
  idempotent; needs root — sudo or docker-chroot fallback both work).

Validated E2E: smoke-test injection delivered to Maildir; agent-sent notification
listed and read back with decoded headers/body.

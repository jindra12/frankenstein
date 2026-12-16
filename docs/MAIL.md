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

## Outbound relay: Brevo (2026-12-16)

Gmail rejects direct MX from this residential IP, so outbound relays through
Brevo (smtp.mailjet.com:587, STARTTLS + SASL; free ~200 mails/day). Gotchas that cost an hour: AUTH must follow STARTTLS (set smtp_tls_security_level=encrypt), and sasl_passwd is COLON-separated user:password — space-separated silently auths with the whole string as username. Helper: scripts/smtp-relay-set.sh <host:port> <login> <pass>..
Sender rewriting: @oracle-prague.tail07fa76.ts.net → jindra12.underdark@gmail.com.
Credentials live in /etc/postfix/sasl_passwd (root-only), never in the repo.
Quota discipline (owner-mandated): digest progress into single mails, hard cap
~250/day, no trivial-event notifications. Full rules: .github/skills/email-notify/.

WebUI integration: oracle_models v1.9.39 `send_email(to, subject, body)` tool via
the control bridge POST /email — chat agents notify the owner after deep research,
complex tasks, and finished renders/animations; long orchestrations email per
finished sub-task.

## Sender identity (2026-12-16)

Brevo sender validation for @oracle-prague.tail07fa76.ts.net addresses is
impossible: the zone has no public DNS (MagicDNS is tailnet-only, verified via
dig NS/MX @8.8.8.8 = empty), so Brevo's activation emails can never route in.
The owner's gmail identity (jindra12.underdark@gmail.com) is Active in Brevo;
postfix rewrites every outbound envelope sender to it via
/etc/postfix/generic (smtp_generic_maps). Sending needs no further validation.

## Relay swap: Mailjet -> Brevo (2026-12-16, owner decision)

Owner dropped Mailjet for Brevo (privacy). Postfix now points at
smtp-relay.brevo.com:587 with a placeholder credential; when the real Brevo
login + xsmtpsib key arrive, run: scripts/smtp-relay-set.sh smtp-relay.brevo.com:587 c8f098001@smtp-brevo.com <key>. The Brevo SMTP login is the GENERATED id from Settings->SMTP (like c8f098001@smtp-brevo.com), NOT the account email.
(colon-format map, STARTTLS via smtp_tls_security_level=encrypt — both proven).
Sender rewrite to the owner's verified Gmail stays in place (/etc/postfix/generic).

## Scheduled briefs (2026-12-16)

scripts/brief-tasks.py: daily scheduled agent tasks, Prague-local times. Registry
config/brief-tasks.json; host cron (*/10) dispatches due tasks into fresh headless
copilot sessions, which write the brief to ~/downloads/briefs/ and email the full
text to the owner (failures email too). Manage via CLI or the WebUI brief_tasks
tool (bridge POST /tasks): add/list/edit/remove/run. Default: morning-brief 09:30.

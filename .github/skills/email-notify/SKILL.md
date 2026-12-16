---
name: email-notify
description: Email notifications from the Oracle of Prague box — send progress/completion mails to the owner (jindra12.underdark@gmail.com) via the local Postfix server relayed through Mailjet. Use when reporting progress, finishing deep research, complex tasks, renders/animations/music, or orchestrating long multi-hour research runs.
---

# Email notifications (Oracle of Prague)

Local Postfix (`frankenstein@oracle-prague.tail07fa76.ts.net`) relays outbound mail
through **Mailjet** (free tier: **300 emails/day**). Local/tailnet delivery is free and
unlimited; only external recipients consume quota.

## How

```bash
# console sessions / scripts:
/home/jan/frankenstein/scripts/mail-send.sh <to> <subject> [body-file|-]
# WebUI chat: use the send_email(to, subject, body) tool (same backend).
# Check remaining headroom before batching: count today's sends
grep -c "$(date +%Y-%m-%d)" <(sudo tail -2000 /var/log/mail.log) # rough proxy
```

## When to email the owner (default: jindra12.underdark@gmail.com)

- **Progress**: after each meaningful milestone of a task the owner asked for
  ("every time you make progress" — owner directive 2026-12-16), not per tool call.
- **Completions**: finished deep research, complex multi-step tasks, animations,
  renders, music — one short email with result path/summary.
- **Long-running orchestration (hours)**: send ONE email per finished research
  sub-task as it lands, plus a final synthesis mail. This lets the owner track an
  overnight run from their phone.

## Quota discipline (owner-mandated)

- Hard cap: never exceed ~250/day to leave margin under Mailjet's 300.
- Batch chatty progress into one digest mail when several small steps land together.
- Never email on trivial events (file edits, single searches, routine checks).
- On quota exhaustion, fall back to local Maildir + note it in the session output.
#!/usr/bin/env bash
# Local-only mail server: Postfix MTA on loopback + Tailscale IP, Maildir storage.
# Address scheme: frankenstein@oracle-prague.tail07fa76.ts.net
# Inbound: any tailnet node can deliver SMTP straight to the box (:25 on its TS IP).
# Outbound: local injection only (notifications land in Maildir; no external relay).
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

TS_DOMAIN='oracle-prague.tail07fa76.ts.net'
MAIL_USER='frankenstein'
MAILBOX_DIR="$HOME/Maildir/virtual/$MAIL_USER"
TS_IP=$(ip -4 addr show tailscale0 2>/dev/null | awk '/inet /{print $2}' | cut -d/ -f1)
[[ -n ${TS_IP:-} ]] || { echo 'tailscale0 has no IPv4; is Tailscale up?' >&2; exit 3; }

if [[ $EUID -ne 0 ]]; then exec sudo -E bash "$0" "$@"; fi

export DEBIAN_FRONTEND=noninteractive
dpkg -s postfix >/dev/null 2>&1 || {
    echo "$postfix postfix/main_mailer_type select Internet Site" | debconf-set-selections
    echo "$postfix postfix/mailname string $TS_DOMAIN" | debconf-set-selections
    apt-get update -qq
    apt-get install -yq postfix libsasl2-modules  # SASL for future authenticated relays
}

install -d -m 0700 -o jan -g jan "$MAILBOX_DIR/new" "$MAILBOX_DIR/cur" "$MAILBOX_DIR/tmp"

touch /etc/postfix/vmailbox
printf '%s@%s %s/\n' "$MAIL_USER" "$TS_DOMAIN" "$MAIL_USER" > /etc/postfix/vmailbox
postmap hash:/etc/postfix/vmailbox

postconf -e \
    "inet_interfaces = 127.0.0.1, $TS_IP" \
    "myhostname = $TS_DOMAIN" \
    'mydestination = localhost' \
    "virtual_mailbox_domains = $TS_DOMAIN" \
    'virtual_mailbox_base = '"$HOME"'/Maildir/virtual' \
    'virtual_mailbox_maps = hash:/etc/postfix/vmailbox' \
    'virtual_uid_maps = static:1000' \
    'virtual_gid_maps = static:1000' \
    'virtual_minimum_uid = 1000'

systemctl enable --now postfix
systemctl reload postfix 2>/dev/null || systemctl restart postfix

# Smoke test: inject locally, verify delivery into the Maildir.
QID=$(printf 'To: %s@%s\nFrom: postmaster@%s\nSubject: mail-server smoke test %s\n\nok\n' \
      "$MAIL_USER" "$TS_DOMAIN" "$TS_DOMAIN" "$(date +%s)" | /usr/sbin/sendmail -t)
for _ in {1..20}; do
    grep -rlq 'smoke test' "$MAILBOX_DIR/new" "$MAILBOX_DIR/cur" 2>/dev/null && break
    sleep 1
done
grep -rlq 'smoke test' "$MAILBOX_DIR/new" "$MAILBOX_DIR/cur" 2>/dev/null || {
    echo 'postfix running but local delivery failed; check: mailq; journalctl -u postfix' >&2; exit 5; }
echo "Local mail ready: frankenstein@$TS_DOMAIN (inbound from tailnet via :25 on $TS_IP)."
#!/usr/bin/env bash
# Point postfix at the Brevo SMTP relay: brevo-relay-set.sh <brevo-login-email> <xsmtpsib-key>
set -Eeuo pipefail
LOGIN=${1:?usage: brevo-relay-set.sh <login-email> <api-key>}
KEY=${2:?usage: brevo-relay-set.sh <login-email> <api-key>}
[[ $EUID -ne 0 ]] && exec sudo -E bash "$0" "$LOGIN" "$KEY"
printf '[smtp-relay.brevo.com]:587 %s %s\n' "$LOGIN" "$KEY" > /etc/postfix/sasl_passwd
chmod 0600 /etc/postfix/sasl_passwd
postmap hash:/etc/postfix/sasl_passwd
systemctl restart postfix
sleep 2
echo "Brevo relay active; flushing queue:"
postqueue -f || true
mailq | head -3

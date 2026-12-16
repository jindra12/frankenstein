#!/usr/bin/env bash
# Point postfix at an external SMTP relay: smtp-relay-set.sh <relay-host>:<port> <login> <password>
set -Eeuo pipefail
RELAY=${1:?usage: smtp-relay-set.sh <host:port> <login> <password>}
LOGIN=${2:?}; PASS=${3:?}
[[ $EUID -ne 0 ]] && exec sudo -E bash "$0" "$@"
printf '[%s] %s:%s\n' "${RELAY%%:*}:${RELAY##*:}" "$LOGIN" "$PASS" > /etc/postfix/sasl_passwd
chmod 0600 /etc/postfix/sasl_passwd
postmap hash:/etc/postfix/sasl_passwd
postconf -e "relayhost = [$RELAY]" \
    'smtp_sasl_auth_enable = yes' \
    'smtp_sasl_password_maps = hash:/etc/postfix/sasl_passwd' \
    'smtp_sasl_security_options = noanonymous' \
    'smtp_tls_security_level = encrypt'
systemctl restart postfix
sleep 2
postqueue -f || true
echo "relay active:"; mailq | head -3; systemctl is-active postfix

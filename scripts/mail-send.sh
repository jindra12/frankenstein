#!/usr/bin/env bash
# Send a local email: mail-send.sh <to> <subject> [body-file|-]
# Body defaults to stdin when the arg is '-' or omitted. Injection via the local
# Postfix MTA; from: frankenstein@oracle-prague.tail07fa76.ts.net.
set -Eeuo pipefail
TO=${1:?usage: mail-send.sh <to> <subject> [body-file|-]}
SUBJ=${2:?usage: mail-send.sh <to> <subject> [body-file|-]}
BODY=${3:--}
FROM='frankenstein@oracle-prague.tail07fa76.ts.net'
if [[ $BODY == '-' ]]; then BODY=$(cat); fi
printf 'To: %s\nFrom: %s\nSubject: %s\nContent-Type: text/plain; charset=utf-8\n\n%s' \
    "$TO" "$FROM" "$SUBJ" "$BODY" | /usr/sbin/sendmail -t
echo "queued to $TO"
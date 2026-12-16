#!/usr/bin/env bash
# Enable WebUI's native speech-to-text engine (bundled faster-whisper, CPU int8):
# mic dictation in chat plus automatic transcription of audio/video attachments.
# Pins the multilingual large-v3-turbo ct2 weights inside the persistent WebUI
# data mount (no new runtime, no external service). Idempotent.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
WHISPER_REPO='deepdml/faster-whisper-large-v3-turbo-ct2'
WHISPER_REV='4df90f75321148c3a29a9e2351b7ddf8f5b115a8'
CACHE="$ROOT/.oracle/webui-data/cache/whisper/models"
# Container-side absolute path of the pinned snapshot (WebUI accepts a local dir).
SNAPSHOT="/app/backend/data/cache/whisper/models/models--deepdml--faster-whisper-large-v3-turbo-ct2/snapshots/$WHISPER_REV"

mkdir -p "$CACHE"

snapshot_glob="$CACHE/models--deepdml--faster-whisper-large-v3-turbo-ct2"
if [[ ! -d "$snapshot_glob" ]]; then
    echo "Downloading pinned $WHISPER_REPO @ $WHISPER_REV ..."
    HF_HOME="$CACHE" "$ROOT/.oracle/runtimes/whisper-asr/bin/python" - <<EOF
from huggingface_hub import snapshot_download
snapshot_download('$WHISPER_REPO', revision='$WHISPER_REV', cache_dir='$CACHE')
EOF
else
    echo 'Whisper weights already cached.'
fi

WHISPER_REV="$WHISPER_REV" python3 - "$ROOT" <<'EOF'
import json, os, sqlite3, sys, time
root = sys.argv[1]
os.umask(0o077)
db = os.path.join(root, '.oracle/webui-data/webui.db')
if not os.path.exists(db):
    raise SystemExit('WebUI database missing; run the webui module first.')
import os
rev = os.environ['WHISPER_REV']
snapshot = f'/app/backend/data/cache/whisper/models/models--deepdml--faster-whisper-large-v3-turbo-ct2/snapshots/{rev}'
settings = {
    # Empty engine string selects WebUI's bundled faster-whisper dispatch branch.
    'audio.stt.engine': '',
    'audio.stt.whisper_model': snapshot,
}
con = sqlite3.connect(db, timeout=30)
backup = os.path.join(root, '.oracle/backups/webui-stt-config.json')
os.makedirs(os.path.dirname(backup), exist_ok=True)
if not os.path.exists(backup):
    prior = {k: con.execute('select value, updated_at from config where key=?', (k,)).fetchone()
             for k in settings}
    with open(backup, 'w') as f:
        json.dump(prior, f, indent=2)
with con:
    for key, value in settings.items():
        con.execute(
            'insert into config(key,value,updated_at) values(?,?,?) '
            'on conflict(key) do update set value=excluded.value, updated_at=excluded.updated_at',
            (key, json.dumps(value), int(time.time())))
print('WebUI speech-to-text enabled: native whisper engine, large-v3-turbo (multilingual, CPU int8).')
EOF

echo 'Done. Audio files attached in chat are transcribed automatically; the mic button uses the same engine.'
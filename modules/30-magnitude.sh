#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || { echo 'No validated Magnitude archive for this platform.' >&2; exit 3; }
readarray -t pin < <(python3 - "$ROOT/config/magnitude.lock.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
for key in ('version','url','sha256','bytes'): print(p[key])
PY
)
version=${pin[0]}; url=${pin[1]}; digest=${pin[2]}; bytes=${pin[3]}
state="$ROOT/.oracle"
archive="$state/downloads/magnitude-$version.tar.gz"
dest="$state/runtimes/magnitude/$version"
mkdir -p "$state/downloads" "$dest"
python3 "$ROOT/oracle/control.py" guard --disk-bytes "$((bytes * 5))"
if [[ ! -f $archive ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --connect-timeout 15 \
        --retry 3 --max-filesize "$bytes" --output "$archive.part" "$url"
    printf '%s  %s\n' "$digest" "$archive.part" | sha256sum --check
    mv "$archive.part" "$archive"
fi
printf '%s  %s\n' "$digest" "$archive" | sha256sum --check
# Validate every member before extraction: official CLI-only archive is flat.
python3 - "$archive" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as archive:
    for member in archive.getmembers():
        assert member.isfile() and '/' not in member.name and member.name not in ('.','..'), member.name
PY
tar -xzf "$archive" -C "$dest" --no-same-owner
[[ $("$dest/magnitude" --version) == "$version" ]]
"$dest/magnitude" --help
echo "Pinned CLI installed at $dest/magnitude; inference remains unvalidated."

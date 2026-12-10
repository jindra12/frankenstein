#!/usr/bin/env bash
# Orchestrate maintained session-migrate and official OpenCode; no converter code.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
umask 077
tool="$ROOT/.oracle/runtimes/session-migrate/0.13.0/bin/smigrate"
[[ -x $tool ]] || { echo 'Run ./install.sh session-migrate first.' >&2; exit 3; }
case "${1:-}" in
  --all-local) mapfile -d '' sources < <(find "${CODEX_HOME:-$HOME/.codex}/sessions" -type f -name '*.jsonl' -print0 | sort -z) ;;
  --source) [[ $# == 2 ]] || exit 2; sources=("$2") ;;
  *) echo 'Usage: scripts/migrate-codex.sh --all-local | --source /path/to/rollout.jsonl' >&2; exit 2 ;;
esac
[[ ${#sources[@]} -gt 0 ]] || { echo 'No local Codex rollout histories found.' >&2; exit 3; }
state="$ROOT/.oracle/migrations/session-migrate"
mkdir -p "$state"
python3 - "$ROOT" "$state" <<'PY'
import pathlib,sqlite3,sys
root=pathlib.Path(sys.argv[1]);destination=pathlib.Path(sys.argv[2])/'opencode-before-import.db'
if not destination.exists():
    source=root/'.oracle/opencode/data/opencode/opencode.db'
    reader=sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True);writer=sqlite3.connect(destination)
    reader.backup(writer);writer.close();reader.close();destination.chmod(0o600)
PY
for source in "${sources[@]}"; do
    inspection=$("$tool" inspect --json --format codex "$source")
    id=$(jq -er '.session_id' <<< "$inspection")
    [[ $id =~ ^[0-9a-fA-F-]{36}$ ]] || { echo 'Unsupported source session identity.' >&2; exit 3; }
    import_id="$id"
    prefix="$state/$id"
    if [[ -f $prefix.source.jsonl ]] && ! cmp --silent "$source" "$prefix.source.jsonl"; then
        digest=$(jq -er '.sha256' <<< "$inspection")
        import_id=$(python3 -c 'import sys,uuid;print(uuid.uuid5(uuid.UUID(sys.argv[1]),sys.argv[2]))' "$id" "$digest")
        prefix="$state/$id-${digest:0:12}"
    fi
    if [[ -f $prefix.source.jsonl ]]; then
        cmp --silent "$source" "$prefix.source.jsonl" || { echo 'Source changed during snapshot; retry after Codex finishes writing.' >&2; exit 3; }
    else cp --reflink=auto "$source" "$prefix.source.jsonl"; fi
    [[ $(sha256sum "$prefix.source.jsonl" | cut -d ' ' -f1) == $(jq -er '.sha256' <<< "$inspection") ]] || { echo 'Source changed during snapshot; retry.' >&2; exit 3; }
    printf '%s\n' "$inspection" > "$prefix.source-inspection.json"
    conversion_source="$prefix.source.jsonl"
    lineage=$(head -n 1 "$prefix.source.jsonl" | jq -c '.payload.history_base // empty')
    if [[ -n $lineage ]]; then
        # Codex stores this fork's inherited transcript as an exact byte-bounded
        # reference. Materialize it with standard head/jq before the maintained
        # converter; retain both original inputs and the lineage descriptor.
        parent_id=$(jq -er '.thread_id' <<< "$lineage")
        parent_end=$(jq -er '.end_byte_offset' <<< "$lineage")
        [[ $parent_id =~ ^[0-9a-fA-F-]{36}$ && $parent_end =~ ^[0-9]+$ ]] || exit 3
        mapfile -d '' parents < <(find "${CODEX_HOME:-$HOME/.codex}/sessions" -type f -name "*$parent_id.jsonl" -print0)
        [[ ${#parents[@]} == 1 ]] || { echo 'Cannot uniquely resolve the fork parent; refusing a partial history.' >&2; exit 3; }
        [[ $(stat -c %s "${parents[0]}") -ge $parent_end ]] || exit 3
        [[ -z $(head -n 1 "${parents[0]}" | jq -c '.payload.history_base // empty') ]] || { echo 'Nested fork lineage needs upstream support; refusing to discard ancestry.' >&2; exit 3; }
        head -c "$parent_end" "${parents[0]}" > "$prefix.parent-prefix.jsonl"
        printf '%s\n' "$lineage" > "$prefix.lineage.json"
        conversion_source="$prefix.expanded.jsonl"
        {
            head -n 1 "$prefix.source.jsonl" | jq -c 'del(.payload.history_base, .ordinal)'
            jq -c 'select(.type != "session_meta") | del(.ordinal)' "$prefix.parent-prefix.jsonl"
            jq -c 'select(.type != "session_meta") | del(.ordinal)' "$prefix.source.jsonl"
        } | jq -cs 'to_entries[] | .value + {ordinal: .key}' > "$conversion_source"
    fi
    if [[ ! -f $prefix.opencode.json ]]; then
        "$tool" convert "$conversion_source" --format codex --to opencode \
            --target-cli-version 2.0.22 --model-provider oracle --model qwen4 \
            --session-id "$import_id" --cwd "$ROOT" --output "$prefix.opencode.json" > "$prefix.conversion-report.json"
    fi
    target_id=$(jq -er '.info.id' "$prefix.opencode.json")
    "$ROOT/scripts/opencode.sh" --server http://127.0.0.1:4096 session import \
        --directory "$ROOT" "$prefix.opencode.json"
    "$ROOT/scripts/opencode.sh" --server http://127.0.0.1:4096 session export \
        "$target_id" > "$prefix.native-export.json"
    python3 "$ROOT/scripts/verify-codex-import.py" "$conversion_source" \
        "$prefix.native-export.json" "$prefix.verified.json"
    if [[ $conversion_source != "$prefix.source.jsonl" ]]; then
        python3 "$ROOT/scripts/verify-codex-import.py" "$prefix.source.jsonl" \
            "$prefix.native-export.json" "$prefix.child-verified.json"
    fi
done
python3 - "$state" <<'PY'
import json,pathlib,sys
state=pathlib.Path(sys.argv[1]);latest={}
for path in state.glob('*.verified.json'):
    report=json.loads(path.read_text())
    if not report.get('passed'):continue
    key=path.name[:36]
    if key not in latest or path.stat().st_mtime>latest[key][0]:latest[key]=(path.stat().st_mtime,report)
lines=['# Imported Codex conversations','','Private index; keep out of Git.','']
for source,(_,report) in sorted(latest.items()):
    lines.extend([f'- Source `{source}` -> OpenCode `{report["session_id"]}`; visible messages including inherited context: {report["visible_source_messages"]}',
        f'  Resume: `./scripts/opencode.sh --server http://127.0.0.1:4096 --session {report["session_id"]}`'])
(state/'INDEX.md').write_text('\n'.join(lines)+'\n')
PY
echo 'Codex imports verified. Private snapshots, manifests and native exports: .oracle/migrations/session-migrate/'

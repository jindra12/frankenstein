#!/usr/bin/env bash
# Upstream engine plus the owner's launch-row fix, through the upstream override.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || exit 3
command -v cargo >/dev/null
command -v strip >/dev/null
readarray -t pin < <(python3 - "$ROOT/config/magnitude.lock.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
print(p['version']); print(p['commit']); print(p['inference_patch']['installation'])
PY
)
version=${pin[0]}; revision=${pin[1]}
[[ $version == 0.3.25 ]] || { echo 'Patch requires review for this release.' >&2; exit 3; }
source_dir="$ROOT/.oracle/builds/magnitude-$version-patched"
patch="$ROOT/config/patches/magnitude-vulkan-launch-1024.patch"
dest="$ROOT/.oracle/runtimes/magnitude-inference/${pin[2]}"
python3 - "$ROOT" <<'PY'
import hashlib,json,pathlib,re,sys
r=pathlib.Path(sys.argv[1]); p=json.loads((r/'config/magnitude.lock.json').read_text())['inference_patch']
blocks=[]
for entry in [p]+p.get('additional_patches',[]):
    raw=(r/entry['path']).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==entry['sha256'], 'Inference patch checksum mismatch'
    blocks.extend(b for b in re.split(b'(?m)(?=^diff --git )',raw) if b)
(r/'.oracle/magnitude-patches-expected.diff').write_bytes(b''.join(sorted(blocks,key=lambda b:b.splitlines()[0])))
PY
readarray -t patches < <(python3 - "$ROOT" <<'PY'
import json,pathlib,sys
r=pathlib.Path(sys.argv[1]);p=json.loads((r/'config/magnitude.lock.json').read_text())['inference_patch']
for entry in [p]+p.get('additional_patches',[]): print(r/entry['path'])
PY
)
python3 "$ROOT/oracle/control.py" guard --ram-bytes 8000000000 --disk-bytes 25000000000
if [[ ! -d $source_dir ]]; then
    git init "$source_dir"
    git -C "$source_dir" remote add origin https://github.com/magnitudedev/magnitude
    git -C "$source_dir" fetch --depth=1 origin "$revision"
    git -C "$source_dir" checkout --detach FETCH_HEAD
fi
[[ $(git -C "$source_dir" rev-parse HEAD) == "$revision" ]]
for source_patch in "${patches[@]}"; do
    if ! git -C "$source_dir" apply --reverse --check "$source_patch" 2>/dev/null; then
        git -C "$source_dir" apply --check "$source_patch"
        git -C "$source_dir" apply "$source_patch"
    fi
done
# Refuse any additional source changes, including changes to the owner's fix.
git -C "$source_dir" diff --binary HEAD > "$ROOT/.oracle/magnitude-patch-current.diff"
cmp "$ROOT/.oracle/magnitude-patches-expected.diff" "$ROOT/.oracle/magnitude-patch-current.diff"
export CARGO_BUILD_JOBS=4
export CARGO_TARGET_DIR="$ROOT/.oracle/builds/magnitude-src/inference/target"
cargo +1.91.1 build --manifest-path "$source_dir/inference/Cargo.toml" --release --locked \
    -p magnitude-service-server --bin magnitude-inference
cargo +1.91.1 test --manifest-path "$source_dir/inference/Cargo.toml" --release --locked \
    -p magnitude-engine --lib planning::tests::local_vulkan_launch_boundary_preserves_patch
cargo +1.91.1 test --manifest-path "$source_dir/inference/Cargo.toml" --release --locked \
    -p magnitude-engine --lib planning::tests::large_prefill_classes_admitted_on_cuda_and_metal
cargo +1.91.1 test --manifest-path "$source_dir/inference/Cargo.toml" --release --locked --lib \
    -p magnitude-engine -p magnitude-scheduler queued_prefill_cannot_make_a_513_row_launch
mkdir -p "$dest/bin" "$dest/runtime"
python3 "$ROOT/scripts/magnitude-inference-assets.py" "$dest"
strip --strip-debug "$CARGO_TARGET_DIR/release/magnitude-inference" -o "$dest/bin/magnitude-inference.new"
chmod +x "$dest/bin/magnitude-inference.new"
if [[ -f $dest/bin/magnitude-inference ]] && cmp -s "$dest/bin/magnitude-inference.new" "$dest/bin/magnitude-inference"; then
    rm -f -- "$dest/bin/magnitude-inference.new"
else
    mv "$dest/bin/magnitude-inference.new" "$dest/bin/magnitude-inference"
fi
python3 - "$dest" "$revision" "$patch" "$ROOT/config/magnitude.lock.json" <<'PY'
import hashlib,json,pathlib,subprocess,sys
d=pathlib.Path(sys.argv[1]); binary=d/'bin/magnitude-inference'
identity=json.loads(subprocess.check_output([str(binary),'version','--json']))
assert identity['api_version']==2 and identity['target']=='x86_64-unknown-linux-gnu'
assert identity['rustc'].startswith('rustc 1.91.1 '), identity['rustc']
(d/'installation.json').write_text(json.dumps({'nativeBuild':identity['native_build'],'schemaVersion':1})+'\n')
(d/'provenance.json').write_text(json.dumps({'source_commit':sys.argv[2],
    'patch_sha256':hashlib.sha256(pathlib.Path(sys.argv[3]).read_bytes()).hexdigest(),
    'additional_patches':json.loads(pathlib.Path(sys.argv[4]).read_text())['inference_patch'].get('additional_patches',[]),
    'planner_sha256':hashlib.file_digest((d/'catalog/model-planner-inputs.bundle').open('rb'),'sha256').hexdigest(),
    'binary_sha256':hashlib.file_digest(binary.open('rb'),'sha256').hexdigest(),
    'identity':identity},indent=2)+'\n')
print('Patched upstream inference installation prepared; live model restart and inference checks remain.')
PY

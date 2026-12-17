#!/usr/bin/env bash
# Build the pinned upstream NemoChonk Vulkan branch; no model conversion or patching.
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ $(uname -m) == x86_64 ]] || { echo 'Chonk GPU build is validated on x86_64 only.' >&2; exit 3; }
revision=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["runtime_revision"])' "$ROOT/config/chonk.lock.json")
source_dir=${CHONK_SOURCE_DIR:-$HOME/downloads/llama.cpp}
if [[ ! -d $source_dir/.git ]]; then
  source_dir="$ROOT/.oracle/runtimes/chonk-source"
  if [[ ! -d $source_dir/.git ]]; then git clone --filter=blob:none https://github.com/ggml-org/llama.cpp "$source_dir"; fi
  git -C "$source_dir" fetch origin "$revision"
  git -C "$source_dir" checkout --detach "$revision"
fi
[[ $(git -C "$source_dir" rev-parse HEAD) == "$revision" ]] || { echo 'Chonk runtime revision differs; refusing to alter an existing checkout.' >&2; exit 3; }
[[ -z $(git -C "$source_dir" status --porcelain --untracked-files=no) ]] || { echo 'Chonk runtime source is modified; refusing an unpinned build.' >&2; exit 3; }
cmake -S "$source_dir" -B "$source_dir/build-vulkan" -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_VULKAN=ON -DLLAMA_BUILD_UI=OFF -DLLAMA_BUILD_TESTS=OFF
cmake --build "$source_dir/build-vulkan" --target llama-server -j "${ORACLE_BUILD_JOBS:-8}"
mkdir -p "$ROOT/.oracle/runtimes/chonk"
ln -sfn "$source_dir/build-vulkan/bin" "$ROOT/.oracle/runtimes/chonk/bin"
"$ROOT/.oracle/runtimes/chonk/bin/llama-server" --version

#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for tool in cmake ninja c++; do command -v "$tool" >/dev/null; done
readarray -t pin < <(python3 - "$ROOT/config/llama-cpp.lock.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
for key in ('commit','url','sha256'):print(p[key])
PY
)
commit=${pin[0]}; url=${pin[1]}; digest=${pin[2]}
archive="$ROOT/.oracle/downloads/llama-$commit.tar.gz"
source_dir="$ROOT/.oracle/sources/llama.cpp-$commit"
build="$ROOT/.oracle/runtimes/llama-cpu-$commit"
mkdir -p "$ROOT/.oracle/downloads" "$ROOT/.oracle/sources"
python3 "$ROOT/oracle/control.py" guard --ram-bytes 8000000000 --disk-bytes 4000000000
if [[ ! -f $archive ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 \
        --connect-timeout 20 --output "$archive.part" "$url"
    printf '%s  %s\n' "$digest" "$archive.part" | sha256sum --check
    mv "$archive.part" "$archive"
fi
printf '%s  %s\n' "$digest" "$archive" | sha256sum --check
# Python's data filter rejects traversal and unsafe symlinks.
python3 - "$archive" "$ROOT/.oracle/sources" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as archive:archive.extractall(sys.argv[2], filter='data')
PY
cmake -S "$source_dir" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DGGML_NATIVE=ON -DGGML_CUDA=OFF -DGGML_VULKAN=OFF -DGGML_HIP=OFF \
    -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
    -DLLAMA_BUILD_IS_DEV=OFF -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_COMMIT="$commit"
# Limit compilation memory and shared bandwidth on APUs.
jobs=$(nproc); (( jobs <= 8 )) || jobs=8
cmake --build "$build" --target llama-server llama-cli llama-bench --parallel "$jobs"
"$build/bin/llama-server" --version
"$build/bin/llama-cli" --help > "$ROOT/.oracle/llama-cpu-help.txt"
echo 'CPU runtime compiled and CLI validated; model inference is a separate validation step.'

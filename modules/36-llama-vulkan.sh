#!/usr/bin/env bash
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
for tool in cmake ninja c++ glslc; do command -v "$tool" >/dev/null; done
[[ $(uname -s) == Linux ]] || { echo 'This Vulkan module is currently validated on Linux.' >&2; exit 3; }
readarray -t pin < <(python3 - "$ROOT/config/llama-vulkan.lock.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
for key in ('commit','url','sha256'):print(p[key])
PY
)
commit=${pin[0]}; url=${pin[1]}; digest=${pin[2]}
archive="$ROOT/.oracle/downloads/llama-$commit.tar.gz"
source_root="$ROOT/.oracle/sources/llama-vulkan"
source_dir="$source_root/llama.cpp-$commit"
build="$ROOT/.oracle/runtimes/llama-vulkan-$commit"
mkdir -p "$ROOT/.oracle/downloads" "$source_root"
python3 "$ROOT/oracle/control.py" guard --ram-bytes 8000000000 --disk-bytes 4000000000
if [[ ! -f $archive ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 \
        --connect-timeout 20 --output "$archive.part" "$url"
    printf '%s  %s\n' "$digest" "$archive.part" | sha256sum --check
    mv "$archive.part" "$archive"
fi
printf '%s  %s\n' "$digest" "$archive" | sha256sum --check
readarray -t headers < <(python3 - "$ROOT/config/spirv-headers.lock.json" <<'PY'
import json,sys
p=json.load(open(sys.argv[1]))
for key in ('url','filename','sha256'):print(p[key])
PY
)
header_archive="$ROOT/.oracle/downloads/${headers[1]}"
header_prefix="$ROOT/.oracle/runtimes/build-deps/spirv-headers-1.6.1-1.4.341.0"
if [[ ! -f $header_archive ]]; then
    curl --fail --location --proto '=https' --proto-redir '=https' --retry 3 \
        --output "$header_archive.part" "${headers[0]}"
    printf '%s  %s\n' "${headers[2]}" "$header_archive.part" | sha256sum --check
    mv "$header_archive.part" "$header_archive"
fi
printf '%s  %s\n' "${headers[2]}" "$header_archive" | sha256sum --check
mkdir -p "$header_prefix"
dpkg-deb --extract "$header_archive" "$header_prefix"
python3 - "$archive" "$source_root" <<'PY'
import sys,tarfile
with tarfile.open(sys.argv[1]) as archive:archive.extractall(sys.argv[2], filter='data')
PY
cmake -S "$source_dir" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH="$header_prefix/usr" \
    -DGGML_NATIVE=ON -DGGML_CUDA=OFF -DGGML_VULKAN=ON -DGGML_HIP=OFF \
    -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
    -DLLAMA_BUILD_IS_DEV=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_COMMIT="$commit"
jobs=$(nproc); (( jobs <= 4 )) || jobs=4
cmake --build "$build" --target llama-server llama-cli llama-bench --parallel "$jobs"
"$build/bin/llama-server" --version
"$build/bin/llama-cli" --list-devices > "$ROOT/.oracle/llama-vulkan-devices.txt" 2>&1
echo 'Pinned Vulkan runtime built; actual model inference is a separate required check.'

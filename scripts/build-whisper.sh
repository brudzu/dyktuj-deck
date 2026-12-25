#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
work="${BUILD_DIR:-$PWD/build}"
mkdir -p "$work" bin
tag=v1.9.6
src="$work/whisper.cpp-${tag#v}"
archive="$work/whisper-$tag.tar.gz"
if [ ! -f "$archive" ]; then
  curl -fL --retry 3 "https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/$tag" -o "$archive.part"
  mv "$archive.part" "$archive"
fi
echo "7ab15dc88022d2425ad94dcffd8abbf1b6d7018089b4e48d6b40780738e0b445  $archive" | sha256sum --check
tar -xzf "$archive" -C "$work"
cmake -S "$src" -B "$work/native" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DGGML_OPENMP=OFF -DGGML_CCACHE=OFF \
  -DGGML_AVX=ON -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON \
  -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DWHISPER_BUILD_SERVER=OFF \
  -DCMAKE_EXE_LINKER_FLAGS="-static-libgcc -static-libstdc++" "$@"
cmake --build "$work/native" --target whisper-cli --parallel "${JOBS:-3}"
install -m 755 "$work/native/bin/whisper-cli" bin/whisper-cli
strip bin/whisper-cli
cp "$src/LICENSE" bin/WHISPER-LICENSE
[ ! -f "$src/ggml/LICENSE" ] || cp "$src/ggml/LICENSE" bin/GGML-LICENSE
bin/whisper-cli --help >/dev/null 2>&1

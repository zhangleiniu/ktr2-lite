#!/usr/bin/env bash
# Compiles ES-DE with patches/es-de-*.patch in an ARM64 Ubuntu 24.04 container. Only the program itself is
# replaced in the lite root; its libraries, resources and themes come from the official AppImage of the same version.
# usage: tools/build/build-es-de.sh
# Writes out/bin/es-de. Does nothing if the inputs have not changed. Never touches the handheld.
set -euo pipefail
if [ ! -f /.dockerenv ]; then
    PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
    repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
    downloads=${KTR2_DOWNLOADS:-$repo/downloads}
    [ $# = 0 ] || { sed -n 's/^# //p' "$0"; exit 2; }
    command -v docker >/dev/null || { echo 'docker not found' >&2; exit 1; }
    mkdir -p "$repo/out/bin"
    docker build -q --platform linux/arm64 -t ktr2-lite-es-de - < "$repo/tools/build/es-de.Dockerfile" >/dev/null
    exec docker run --rm --platform linux/arm64 -v "$repo:/repo:ro" -v "$downloads:/downloads:ro" -v "$repo/out/bin:/out" \
        ktr2-lite-es-de bash /repo/tools/build/build-es-de.sh
fi

patches=(/repo/patches/es-de-*.patch)
source=/downloads/es-de-3.5.0-source.tar.gz
sha256=$(sed -n 's/.*"es-de-3.5.0-source.tar.gz".*"sha256": "\([0-9a-f]*\)".*/\1/p' /repo/downloads.lock.json)
echo "$sha256  $source" | sha256sum -c --quiet
inputs=$(cat /repo/tools/build/es-de.Dockerfile "$0" "$source" "${patches[@]}" | sha256sum | cut -d' ' -f1)
if [ -f "/out/es-de" ] && [ "$(cat "/out/es-de.inputs" 2>/dev/null)" = "$inputs" ]; then
    echo "es-de is up to date"; exit
fi

mkdir /tmp/es-de; cd /tmp/es-de
tar xzf "$source" --strip-components=1
for p in "${patches[@]}"; do patch -p1 --fuzz=0 < "$p"; done
# The options of tools/create_AppImage_AArch64.sh. The AppImage's libraries are in ../lib.
cmake -DAPPIMAGE_BUILD=on -DBUNDLED_CERTS=on -DCMAKE_BUILD_WITH_INSTALL_RPATH=on -DCMAKE_INSTALL_RPATH='$ORIGIN/../lib' . > /tmp/log 2>&1 || { tail -40 /tmp/log; exit 1; }
make -j"$(nproc)" es-de > /tmp/log 2>&1 || { grep -m5 -B2 -A10 'error' /tmp/log; tail -20 /tmp/log; exit 1; }
strip es-de
readelf -d es-de | grep -q 'RUNPATH.*\[$ORIGIN/../lib\]' || { echo 'wrong library path'; exit 1; }
install -m 755 es-de "/out/es-de"
echo "$inputs" > "/out/es-de.inputs"
ls -l "/out/es-de"

#!/usr/bin/env bash
# Compiles PanVK 27.0.0 for the kbase kernel driver, with patches/panvk27-*.patch, in an ARM64 Ubuntu 24.04
# container. Fetches the pinned sources of Mesa and of panvk-kbase-android. Takes several minutes.
# usage: tools/build/build-panvk.sh
# Writes out/bin/libvulkan_panfrost.so, which "ktr2.py deploy-graphics" installs. Never touches the handheld.
set -euo pipefail
if [ ! -f /.dockerenv ]; then
    PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
    repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
    [ $# = 0 ] || { sed -n 's/^# //p' "$0"; exit 2; }
    command -v docker >/dev/null || { echo 'docker not found' >&2; exit 1; }
    mkdir -p "$repo/out/bin"
    docker build -q --platform linux/arm64 -t ktr2-lite-panvk - < "$repo/tools/build/panvk.Dockerfile" >/dev/null
    exec docker run --rm --platform linux/arm64 -v "$repo:/repo:ro" -v "$repo/out/bin:/out" \
        ktr2-lite-panvk bash /repo/tools/build/build-panvk.sh
fi

fetch() { # folder, address, commit
    git init -q "$1"; git -C "$1" remote add origin "$2"
    git -C "$1" fetch -q --depth 1 origin "$3"; git -C "$1" checkout -q FETCH_HEAD
}
fetch /tmp/kbase https://github.com/zenithblue-oss/panvk-kbase-android 74878b127b3bfddaae68a6dc79d028208934a5ea
fetch /tmp/mesa https://gitlab.freedesktop.org/mesa/mesa.git 3d8cf514edb55209111fbda3dbc6d6cb48717af0
cd /tmp/mesa
for p in /tmp/kbase/patches/mesa-27/0*.patch /repo/patches/panvk27-*.patch; do git apply --whitespace=nowarn "$p"; done
export CC=clang-18 CXX=clang++-18 PATH=/usr/lib/rust-1.97/bin:$PATH
(meson setup build . -Dbuildtype=release -Dplatforms=x11,wayland -Dgallium-drivers= -Dvulkan-drivers=panfrost \
    -Dpanfrost-kmds=kbase -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dopengl=false -Dglx=disabled \
    -Dgbm=disabled -Dzstd=disabled -Dlibunwind=disabled -Ddisplay-info=disabled && ninja -C build) > /tmp/log 2>&1 ||
    { grep -m5 -A10 -i 'error' /tmp/log; tail -20 /tmp/log; exit 1; }
strip -o /out/libvulkan_panfrost.so build/src/panfrost/vulkan/libvulkan_panfrost.so
# The handheld does not have these libraries.
! readelf -d /out/libvulkan_panfrost.so | grep -E 'NEEDED.*(keysyms|display-info)' || exit 1
ls -l /out/libvulkan_panfrost.so

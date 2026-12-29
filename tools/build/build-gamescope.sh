#!/usr/bin/env bash
# Compiles gamescope with patches/gamescope-kbase-*.patch in an ARM64 Ubuntu 24.04 container, by means of the
# upstream build in tools/build_gamescope_noble_*.sh. Fetches the pinned sources. Takes several minutes.
# usage: tools/build/build-gamescope.sh
# Writes out/bin/gamescope, which "ktr2.py deploy-graphics" installs. Never touches the handheld.
set -euo pipefail
if [ ! -f /.dockerenv ]; then
    PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
    repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
    [ $# = 0 ] || { sed -n 's/^# //p' "$0"; exit 2; }
    command -v docker >/dev/null || { echo 'docker not found' >&2; exit 1; }
    mkdir -p "$repo/out/bin"
    exec docker run --rm --platform linux/arm64 -v "$repo:/repo:ro" -v "$repo/out/bin:/out" \
        ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 \
        bash /repo/tools/build/build-gamescope.sh
fi

fetch() { # folder, address, commit or tag
    git init -q "$1"; git -C "$1" remote add origin "$2"
    git -C "$1" fetch -q --depth 1 origin "$3"; git -C "$1" checkout -q FETCH_HEAD
}
export DEBIAN_FRONTEND=noninteractive
(apt-get update && apt-get install -y --no-install-recommends ca-certificates git python3) > /tmp/log 2>&1 || { tail -20 /tmp/log; exit 1; }

# The layout that the upstream scripts expect
input=/q10-input; source=$input/gamescope-source; mkdir -p $input/patches $input/noble-deps
fetch $source https://github.com/OpenGamingCollective/gamescope.git refs/tags/3.17.0-ogc1:refs/tags/3.17.0-ogc1
git -C $source submodule update -q --init --recursive --depth 1
fetch $source/subprojects/glm https://github.com/g-truc/glm.git 0af55ccecd98d4e5a8d1fad7de25ba429d60e863
fetch $source/subprojects/stb https://github.com/nothings/stb.git 5736b15f7ea0ffb08dd38af21067c314d6a3aae9
while read -r name url commit; do fetch "$input/noble-deps/$name" "$url" "$commit"; done <<'END'
vulkan-headers https://github.com/KhronosGroup/Vulkan-Headers 2fa203425eb4af9dfc6b03f97ef72b0b5bcb8350
wayland https://gitlab.freedesktop.org/wayland/wayland.git 736d12ac67c20c60dc406dc49bb06be878501f86
wayland-protocols https://gitlab.freedesktop.org/wayland/wayland-protocols.git 88223018d1b578d0d8869866da66d9608e05f928
libdrm https://gitlab.freedesktop.org/mesa/drm.git 33fab8cbca7f7581e955a675597d14412702edc4
pixman https://gitlab.freedesktop.org/pixman/pixman.git 9cc163c9da0fb4da430641715313d95a6ec466d9
libxkbcommon https://github.com/xkbcommon/libxkbcommon 76740e0c4583ae49675e7ba8213d31ee09aa00d2
END
echo '{}' > $input/noble-deps/dependencies.json

# The v6 patch lacks four new files and has "-dirty" marks of submodules, which patch cannot apply.
cp /repo/patches/gamescope-kbase-headers.patch $input/patches/0001-headers.patch
python3 - <<'END'
import re
parts = re.split(r'(?m)^(?=diff --git )', open('/repo/patches/gamescope-kbase-compat-v6.patch').read())
open('/q10-input/patches/0002-kbase-compat-v6.patch', 'w').write(''.join(p for p in parts if '\n-Subproject commit ' not in p))
END
cp /repo/patches/gamescope-kbase-dmabuf.patch $input/patches/0003-dmabuf.patch
cp /repo/patches/gamescope-kbase-raster.patch $input/patches/0004-raster.patch

for f in arm64 deps; do sed "s/ -j [12]$/ -j $(nproc)/" /repo/tools/build_gamescope_noble_$f.sh > /root/build-$f.sh; done
bash /root/build-arm64.sh > /tmp/log 2>&1 || { grep -m5 -A10 -i 'error' /tmp/log; tail -20 /tmp/log; exit 1; }
strip -o /out/gamescope /q10-output/stage/usr/bin/gamescope
ls -l /out/gamescope

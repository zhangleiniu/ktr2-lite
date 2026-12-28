#!/usr/bin/env bash
# Makes out/image/init_boot_a.img: upstream's image with the faster init from src/bootstrap/init.c.
# usage: tools/build/build-init-boot.sh
# Needs downloads/base/, see docs/DEVELOPMENT.md. Never touches the handheld.
set -euo pipefail
PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
base=${KTR2_DOWNLOADS:-$repo/downloads}/base
name=init_boot_a_q10_6g128_linux_20261206.img
echo "ad324db20e5c6a2103245b39583fb509050783b3d058fa64c1ef75eaa6bc8d5c  $base/$name" | shasum -a 256 -c -
mkdir -p "$repo/out/image"
"$repo/tools/build/compile.sh" init
docker run --rm --platform linux/arm64 -v "$repo:/repo:ro" -v "$base:/base:ro" -v "$repo/out/image:/out" \
    ktr2-lite-build python3 /repo/tools/build/init_boot.py "/base/$name" /repo/out/bin/init /out/init_boot_a.img

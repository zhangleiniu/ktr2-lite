#!/usr/bin/env bash
# Builds the files to publish in out/release/, see docs/DEVELOPMENT.md. Never touches the handheld.
# usage: tools/build/build-release.sh
set -euo pipefail
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
"$repo/tools/build/build-lite-root.sh"
"$repo/tools/build/build-image.sh" --release & image=$!
"$repo/tools/build/build-init-boot.sh"
wait "$image"
cd "$repo/out/release"
cp "$repo/out/image/init_boot_a.img" "$repo/tools/flash/flash.ps1" .
shasum -a 256 userdata.simg init_boot_a.img flash.ps1 | tee SHA256SUMS

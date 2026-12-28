#!/usr/bin/env bash
# Builds the lite root file system in an ARM64 Ubuntu 24.04 container.
# usage: tools/build/build-lite-root.sh [--compare <unpackaged-lite.txt>]
# Needs Docker and the files described in docs/DEVELOPMENT.md. Writes to out/lite-root/.
# Never touches the handheld.
# --compare checks the result against a list exported by tools/on-device/export-state.sh.
set -euo pipefail
PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
downloads=${KTR2_DOWNLOADS:-$repo/downloads}
out=$repo/out/lite-root
compare=()
case "${1:-}" in
    '') ;;
    --compare) [ -f "${2:-}" ] || { echo "no such file: ${2:-}" >&2; exit 2; }
        compare=(-v "$(cd "$(dirname "$2")" && pwd)/$(basename "$2"):/compare.txt:ro") ;;
    *) sed -n 's/^# //p' "$0"; exit 2 ;;
esac
command -v docker >/dev/null || { echo 'docker not found' >&2; exit 1; }
[ -d "$downloads" ] || { echo "no such directory: $downloads" >&2; exit 1; }
mkdir -p "$out"

"$repo/tools/build/compile.sh" boostd
"$repo/tools/build/compile.sh" inputd
"$repo/tools/build/compile.sh" powerbuttond
"$repo/tools/build/compile.sh" es-idle
"$repo/tools/build/build-es-de.sh"
docker build -q --platform linux/arm64 -t ktr2-lite-build "$repo/tools/build" >/dev/null
# --privileged: the script mounts the base image, and /proc in the new root.
# The volume caches the unpacked base system and the Ubuntu packages; it can be deleted.
exec docker run --rm --privileged --platform linux/arm64 \
    -v "$repo:/repo:ro" -v "$downloads:/downloads:ro" -v "$out:/out" \
    -v ktr2-lite-build:/work ${compare[@]+"${compare[@]}"} \
    ktr2-lite-build bash /repo/tools/build/lite-root.sh

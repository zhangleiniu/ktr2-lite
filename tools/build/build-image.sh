#!/usr/bin/env bash
# Makes out/image/userdata.simg, the image to flash, from the result of build-lite-root.sh.
# usage: tools/build/build-image.sh [--release]
# The root password for the USB console comes from KTR2_PASSWORD_FILE or private/root-password.txt.
# The image contains its hash, so do not share the image. Never touches the handheld.
# --release makes an image that can be shared, out/release/userdata.simg: without a password, with
# the USB console disabled, and without the two factory modules.
set -euo pipefail
PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
password=${KTR2_PASSWORD_FILE:-$repo/private/root-password.txt}
out=$repo/out/image
case "${1:-}" in
    '') ;;
    --release) password=/dev/null out=$repo/out/release ;;
    *) sed -n 's/^# //p' "$0"; exit 2 ;;
esac
[ -e "$password" ] || { echo "no password file: $password; the USB console will be disabled" >&2; password=/dev/null; }
mkdir -p "$out"
docker build -q --platform linux/arm64 -t ktr2-lite-build "$repo/tools/build" >/dev/null
# --privileged: the root contains device nodes.
docker run --rm -i --privileged --platform linux/arm64 -v "$repo:/repo:ro" -v "$out:/out" \
    -v ktr2-lite-build:/work ktr2-lite-build python3 /repo/tools/build/image.py ${1:+"$1"} < "$password"

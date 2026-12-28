#!/usr/bin/env bash
# Compiles programs for the handheld in the ARM64 Ubuntu 24.04 container, because the lite root
# has no compiler.
# usage: tools/build/compile.sh boostd|inputd|powerbuttond|es-idle|init
# Writes out/bin/ktr2-<name>, out/bin/libktr2_es_idle.so, or out/bin/init after running its tests. Never touches the handheld.
set -euo pipefail
if [ ! -f /.dockerenv ]; then
    PATH=$PATH:$HOME/.orbstack/bin # where OrbStack puts docker
    repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
    case "${1:-}" in boostd|inputd|powerbuttond|es-idle|init) ;; *) sed -n 's/^# //p' "$0"; exit 2 ;; esac
    command -v docker >/dev/null || { echo 'docker not found' >&2; exit 1; }
    mkdir -p "$repo/out/bin"
    docker build -q --platform linux/arm64 -t ktr2-lite-build "$repo/tools/build" >/dev/null
    exec docker run --rm --platform linux/arm64 -v "$repo:/repo:ro" -v "$repo/out/bin:/out" \
        ktr2-lite-build bash /repo/tools/build/compile.sh "$1"
fi

W=$(mktemp -d); chmod 755 "$W"; cd "$W"
for f in /repo/src/bootstrap/*.c; do sed 's/\r$//' "$f" > "${f##*/}"; done
case "$1" in
boostd)
    gcc -O2 -Wall -Wextra -Wno-unused-result -D_FORTIFY_SOURCE=2 ktr2_boostd.c -o ktr2-boostd -ldl
    strip ktr2-boostd
    install -m 755 ktr2-boostd /out/
    ;;
inputd)
    gcc -O2 -Wall -Wextra -Wno-unused-result -D_FORTIFY_SOURCE=2 ktr2_inputd.c -o ktr2-inputd -ldl
    strip ktr2-inputd
    install -m 755 ktr2-inputd /out/
    ;;
powerbuttond)
    gcc -O2 -Wall -Wextra -Wno-unused-result -static ktr2_powerbuttond.c -o ktr2-powerbuttond
    strip ktr2-powerbuttond
    install -m 755 ktr2-powerbuttond /out/
    ;;
es-idle)
    gcc -O2 -Wall -Wextra -Werror -shared -fPIC ktr2_es_idle.c -o libktr2_es_idle.so -ldl
    strip --strip-unneeded libktr2_es_idle.so
    install -m 644 libktr2_es_idle.so /out/
    ;;
init)
    export SOURCE_DATE_EPOCH=1791547200
    id=$(sha256sum init.c | cut -d' ' -f1)
    flags=(-std=c11 -O2 -Wall -Wextra -Werror -Wformat=2 -fno-ident -static -Wl,--build-id=sha1 "-DKTR2_BUILD_ID=\"$id\"")
    mkdir bin
    pids=()
    for f in init.c test-*.c; do gcc "${flags[@]}" "$f" -o "bin/${f%.c}" & pids+=($!); done
    for p in "${pids[@]}"; do wait "$p" || { echo 'compiling failed'; exit 1; }; done
    strip -s bin/init
    chown -R 1000:1000 bin; cd bin
    as_user() { setpriv --reuid=1000 --regid=1000 --clear-groups "$@"; }
    as_user ./init --self-test > /dev/null || { echo 'self-test failed'; exit 1; }
    rc=0; as_user ./init > /dev/null 2>&1 || rc=$?
    [ "$rc" = 2 ] || { echo 'PID 1 guard failed'; exit 1; }
    for t in test-*; do
        {
            rc=0; as_user timeout 40 "./$t" > "/tmp/$t.txt" 2>&1 || rc=$?
            echo "$t rc=$rc $(tail -n 1 "/tmp/$t.txt" | cut -c1-90)"
            [ "$rc" = 0 ] || touch /tmp/failed
        } &
    done
    wait
    [ ! -e /tmp/failed ] || { echo 'tests failed'; exit 1; }
    install -m 755 init /out/
    ;;
esac
ls -l /out

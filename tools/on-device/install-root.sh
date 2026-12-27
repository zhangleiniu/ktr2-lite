# Installs a built lite root next to the current one, then swaps the two directories.
# The new root is used after a reboot. Started by "ktr2.py install-root" and "ktr2.py rollback-root".
# Variables: MODE=install with URL and SUMS (contents of SHA256SUMS), or MODE=rollback.
set -e
L=${LITE_DIR:-/run/media/steam/lite}
cd "$L"
mounted() { grep -q " $L/$1/" /proc/mounts; }
case "$MODE" in
install)
    for d in rootfs.new rootfs.prev; do
        if mounted $d; then echo "$d is in use; reboot first"; exit 1; fi
    done
    D=$L/incoming; rm -rf "$D" rootfs.new; mkdir "$D"
    trap 'rm -rf "$D"' EXIT
    [ "$(df -Pk . | awk 'NR==2{print $4}')" -gt "${MIN_KB:-10000000}" ] || { echo 'not enough free space'; exit 1; }
    for f in lite-rootfs.tar.gz lite-home.tar.gz lite-mount.sh; do
        python3 -c 'import shutil, sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=30) as r, open(sys.argv[2], "wb") as f: shutil.copyfileobj(r, f, 1 << 20)' "$URL/$f" "$D/$f"
    done
    (cd "$D" && printf '%s\n' "$SUMS" | sha256sum -c)
    mkdir "$D/x"
    tar -xpzf "$D/lite-rootfs.tar.gz" --numeric-owner -C "$D/x"
    [ -x "$D/x/rootfs/usr/sbin/ktr2-lite-client" ]
    # Existing settings, saves and games are kept.
    mkdir -p home
    tar -xpzf "$D/lite-home.tar.gz" --numeric-owner --skip-old-files -C "$L"
    /bin/busybox sh -n "$D/lite-mount.sh"
    cp "$D/lite-mount.sh" lite-mount.sh.new; chmod 644 lite-mount.sh.new; mv -f lite-mount.sh.new lite-mount.sh
    mv "$D/x/rootfs" rootfs.new
    sync
    rm -rf --one-file-system rootfs.prev
    [ ! -e rootfs ] || mv rootfs rootfs.prev
    mv rootfs.new rootfs
    ;;
rollback)
    [ -x rootfs.prev/usr/sbin/ktr2-lite-client ] || { echo 'there is no previous root'; exit 1; }
    [ ! -e rootfs.swap ] || { echo 'rootfs.swap is left from an interrupted rollback'; exit 1; }
    mv rootfs rootfs.swap; mv rootfs.prev rootfs; mv rootfs.swap rootfs.prev
    ;;
*) echo 'MODE must be install or rollback'; exit 2 ;;
esac
sync
echo "$MODE done; the other root is $L/rootfs.prev; reboot to use the new one"

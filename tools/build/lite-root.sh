#!/usr/bin/env bash
# Runs inside the container started by build-lite-root.sh.
set -euo pipefail
[ -f /.dockerenv ] || { echo 'run tools/build/build-lite-root.sh instead' >&2; exit 2; }

# Ubuntu packages come from this moment of the archive, so versions do not drift.
# manifests/packages-lite.txt must match the result; change both together.
SNAPSHOT=20261227T050000Z
# Used by the session, or by the tools in tools/on-device/ (imagemagick, lz4). The ppsspp core needs
# libopengl0, ktr2-settings needs libsdl2-ttf. Programs are compiled by compile.sh, not on the device.
PACKAGES="ca-certificates curl fonts-noto-cjk imagemagick libopengl0 libretro-core-info
    libsdl2-ttf-2.0-0 locales lz4 retroarch retroarch-assets"
# In the base system, but installed again for the fixes in newer versions.
UPDATES="libdw1t64 libexpat1 libstdc++6 mount python3.12 rfkill util-linux"
# In the base system but unused here. The kernel loads firmware from /run/ktr2/firmware.
UNUSED="linux-firmware"
# retroarch-assets depends on 330 MB of fonts for rare scripts and links to NotoSans-Black. The
# default font is NotoSans-SemiCondensed; without it, NotoSans-Black would take its place.
FONTS=/usr/share/fonts/truetype/noto

R=/work/rootfs
L=$R/opt/ktr2-lite
step() { printf '[%3ds] %s\n' "$SECONDS" "$*"; }
unmount_root() {
    local d
    for d in var/cache/apt/archives tmp run dev proc; do
        if mountpoint -q "$R/$d"; then umount -R "$R/$d"; fi
    done
}

exec 9> /work/lock
flock -n 9 || { echo 'another build is running' >&2; exit 1; }

step 'checking the downloads'
python3 - <<'P'
import concurrent.futures, hashlib, json, sys
lock = json.load(open('/repo/downloads.lock.json'))
want = {f['name']: f['sha256'] for f in lock['files']}
want.update({f'cores/{c}_libretro.so': h for c, h in lock['cores']['sha256'].items()})
want['base/' + lock['base']['name']] = lock['base']['sha256']
def check(item):
    name, sha256 = item
    try:
        with open('/downloads/' + name, 'rb') as f:
            return None if hashlib.file_digest(f, 'sha256').hexdigest() == sha256 else f'wrong hash: {name}'
    except OSError as error: return f'{error.strerror}: {name}'
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    bad = [e for e in pool.map(check, want.items()) if e]
if bad: sys.exit('\n'.join(bad))
P
locked() { python3 -c "import json; lock = json.load(open('/repo/downloads.lock.json')); print($1)"; }
image=/downloads/base/$(locked "lock['base']['name']")
base=/work/base-$(locked "lock['base']['sha256'][:16]")
appimage=/downloads/$(locked "next(f['name'] for f in lock['files'] if f['name'].startswith('ES-DE'))")
retroarch=/downloads/$(locked "next(f['name'] for f in lock['files'] if f['name'].endswith('RetroArch.7z'))")

if [ ! -d "$base" ]; then
    step 'unpacking the base system (first run only)'
    rm -rf "${base:?}.part"
    simg2img "$image" /work/base.img
    mkdir -p /mnt/base "$base.part"
    mount -o loop,ro /work/base.img /mnt/base
    cp -a /mnt/base/. "$base.part/"
    umount /mnt/base
    rm /work/base.img
    mv "$base.part" "$base"
fi

step 'copying the base system'
rm -rf /work/rootfs
cp -a --reflink=auto "$base" "$R"
# Only for the first start of Steam: 1 GB.
rm /work/rootfs/opt/ktr2/steam-seed.tar.gz /work/rootfs/opt/ktr2/steam-seed.tar.gz.sha256 \
    /work/rootfs/ktr2-panvk-runtime-20261106.tar.gz
# Libraries for Steam, and the only program that uses them.
rm -r /work/rootfs/opt/ktr2/steam-deps
rm /work/rootfs/usr/sbin/ktr2-steam-client

step 'installing Ubuntu packages'
trap unmount_root EXIT
mount -t proc proc "$R/proc"
mount --rbind /dev "$R/dev"
mount --make-rslave "$R/dev"
# The device mounts its own /run and /tmp here, so nothing written to them is kept.
mount -t tmpfs tmpfs "$R/run"
mount -t tmpfs tmpfs "$R/tmp"
mkdir -p /work/apt/partial
mount --bind /work/apt "$R/var/cache/apt/archives"
mkdir -p "$R/run/ktr2"
cp /etc/resolv.conf "$R/run/ktr2/resolv.conf" # /etc/resolv.conf links here
printf 'deb https://snapshot.ubuntu.com/ubuntu/%s %s main universe\n' \
    "$SNAPSHOT" noble "$SNAPSHOT" noble-updates "$SNAPSHOT" noble-security > "$R/run/build.list"
printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d" # no services are started in this root
chmod 755 "$R/usr/sbin/policy-rc.d"
in_root() { chroot "$R" env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 "$@"; }
apt=(apt-get -q -o Dir::Etc::sourcelist=/run/build.list -o Dir::Etc::sourceparts=- -o Acquire::Retries=3)
{
    in_root "${apt[@]}" update
    # shellcheck disable=SC2086
    in_root "${apt[@]}" purge -y $UNUSED
    # shellcheck disable=SC2086
    in_root "${apt[@]}" -o "Dpkg::Options::=--path-exclude=$FONTS/*" \
        -o "Dpkg::Options::=--path-include=$FONTS/NotoSans-Black.ttf" \
        -o "Dpkg::Options::=--path-include=$FONTS/NotoSans-SemiCondensed.ttf" \
        install -y --no-install-recommends $PACKAGES $UPDATES
    in_root locale-gen zh_CN.UTF-8 en_US.UTF-8
} > /out/apt.log 2>&1 || { tail -30 /out/apt.log; exit 1; }

step 'installing ES-DE, RetroArch and the cores'
mkdir -p "$L/bin" "$L/cores"
offset=$(python3 - "$appimage" <<'P'
import struct, sys
elf = open(sys.argv[1], 'rb').read(64) # the squashfs starts after the ELF section headers
entry_size, entries = struct.unpack_from('<HH', elf, 58)
print(struct.unpack_from('<Q', elf, 40)[0] + entry_size * entries)
P
)
unsquashfs -q -n -o "$offset" -d "$L/es-de" "$appimage" >/dev/null
7z x -y -bso0 -bsp0 -o"$L/bin" "$retroarch" retroarch
for core in $(locked "*lock['cores']['sha256']"); do
    install -m 644 "/downloads/cores/${core}_libretro.so" "$L/cores/"
done
chmod 755 "$L/bin/retroarch"
chown -R 0:0 "$L"
ln -s /opt/ktr2-lite/bin/retroarch "$R/usr/local/bin/retroarch" # comes before Ubuntu's older one in PATH

step 'installing rootfs-lite-overlay'
cd /repo/rootfs-lite-overlay
find . -type f | while read -r f; do
    mode=644
    case "$(head -n1 "$f")" in
        '#!'*python3) mode=755; python3 -c 'import ast, sys; ast.parse(sys.stdin.read())' < "$f" ;;
        '#!'*) mode=755; in_root busybox sh -n < "$f" ;;
    esac
    install -D -o 0 -g 0 -m "$mode" "$f" "$R/$f"
done
cd /
ln -sfn /run/ktr2/localtime "$R/etc/localtime" # maintained by ktr2-timezone in the base system
ln -sfn /run/ktr2/timezone "$R/etc/timezone"

# Font caches record the times of the font directories, so set those first. Otherwise the caches
# would be invalid on the device and the fonts would be scanned again at start-up.
mtime=$(sed -E 's/(....)(..)(..)T(..)(..)(..)Z/\1-\2-\3 \4:\5:\6 UTC/' <<< "$SNAPSHOT")
find /work/rootfs -xdev -newermt "$mtime" -exec touch -h -d "$mtime" {} +
in_root fc-cache -f -s
stale_fonts() { in_root fc-cache -s -v | grep ': caching' || true; }

step 'checking the result'
failed=0
fail() { echo "FAILED: $*"; failed=1; }
in_root dpkg-query -W -f '${Package}:${Architecture} ${Version}\n' | LC_ALL=C sort > /out/packages.txt
diff /repo/manifests/packages-lite.txt /out/packages.txt || fail 'the packages differ from manifests/packages-lite.txt'
in_root fc-match | grep -q '^NotoSans-SemiCondensed' || fail 'the default font has changed'
broken=$(find "$R/usr/share/libretro" -xtype l)
[ -z "$broken" ] || fail "broken links: $broken"
[ -z "$(in_root dpkg --audit)" ] || fail 'dpkg --audit'
in_root env LD_LIBRARY_PATH=/opt/ktr2/panvk/lib sh -c '
    for f in /opt/ktr2-lite/es-de/usr/bin/es-de /opt/ktr2-lite/bin/retroarch /opt/ktr2-lite/cores/*.so; do
        ldd "$f" | sed -n "s|.*not found.*|$f: &|p"
    done' > /tmp/missing
[ -z "$(stale_fonts)" ] || fail "font caches are not valid: $(stale_fonts)"
[ ! -s /tmp/missing ] || { cat /tmp/missing; fail 'missing libraries'; }
in_root /usr/local/bin/retroarch --version > /tmp/version 2>&1 || fail 'retroarch does not start'
grep -m1 -i version /tmp/version || fail 'no RetroArch version'
unmount_root
trap - EXIT
rm -rf /work/rootfs/var/lib/apt/lists/* /work/rootfs/var/cache/apt/*.bin /work/rootfs/var/cache/ldconfig/aux-cache \
    /work/rootfs/var/log/apt /work/rootfs/var/log/dpkg.log /work/rootfs/var/log/alternatives.log /work/rootfs/var/log/fontconfig.log
# The same function that made the list on the device.
eval "$(sed -n '/^unpackaged() {/,/^}/p' /repo/tools/on-device/export-state.sh)"
unpackaged "$R" > /out/unpackaged.txt
if [ -f /compare.txt ]; then
    python3 /repo/tools/build/compare-root.py /compare.txt /out/unpackaged.txt || fail 'the files differ from the device'
fi

step 'writing the archives'
rm -rf /work/home
mkdir -p /work/home/.config/retroarch/system
python3 -m zipfile -e /downloads/PPSSPP.zip /work/home/.config/retroarch/system/
pack() { # output, tar arguments...
    local out=$1; shift
    tar --format=posix --pax-option=delete=atime,delete=ctime --numeric-owner --sort=name --clamp-mtime --mtime="$mtime" -cf - "$@" | pigz -n > "/out/$out.part"
    mv "/out/$out.part" "/out/$out"
}
pack lite-rootfs.tar.gz --xattrs --xattrs-include='*' -C /work rootfs
pack lite-home.tar.gz --owner=1000 --group=1000 -C /work home
install -m 755 /repo/device/lite-mount.sh /out/lite-mount.sh
cd /out
sha256sum lite-rootfs.tar.gz lite-home.tar.gz lite-mount.sh | tee SHA256SUMS
du -h lite-rootfs.tar.gz lite-home.tar.gz
[ "$failed" = 0 ] || { echo 'The archives were written, but a check FAILED.'; exit 1; }
step 'done'

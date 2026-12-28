#!/usr/bin/env bash
# Runs inside the container started by build-lite-root.sh.
set -euo pipefail
[ -f /.dockerenv ] || { echo 'run tools/build/build-lite-root.sh instead' >&2; exit 2; }

# Ubuntu packages come from this moment of the archive, so versions do not drift.
# manifests/packages-lite.txt must match the result; change both together.
SNAPSHOT=20261227T050000Z
# The programs of this project replace the base system's: rootfs-overlay/, rootfs-lite-overlay/ and
# the compiled ktr2-boostd, ktr2-inputd and ktr2-powerbuttond. The result starts the device and contains the session.
# Used by the session, or by the tools in tools/on-device/ (imagemagick, lz4). The ppsspp core needs
# libopengl0, ktr2-settings needs libsdl2-ttf, RetroArch needs libv4l and libxinerama1. Programs are compiled by compile.sh, not on the device.
PACKAGES="ca-certificates curl fonts-noto-cjk imagemagick libopengl0 libretro-core-info
    libsdl2-ttf-2.0-0 libv4l-0t64 libxinerama1 locales lz4 retroarch-assets"
# In the base system but unused here. The kernel loads firmware from /run/ktr2/firmware.
# mesa-vulkan-drivers has no driver for this GPU; ours is in /opt/ktr2/panvk.
UNUSED="linux-firmware mesa-vulkan-drivers openssh-server openssh-sftp-server weston"
# retroarch-assets depends on 330 MB of fonts for rare scripts and links to NotoSans-Black. The
# default font is NotoSans-SemiCondensed; without it, NotoSans-Black would take its place.
FONTS=/usr/share/fonts/truetype/noto
# Not needed on a handheld without a desktop. The licences in /usr/share/doc stay.
EXCLUDE=(/usr/share/{man,info,lintian}/* /usr/share/doc/* /usr/share/fonts/opentype/noto/NotoSerifCJK-*
    /usr/share/locale/*/LC_MESSAGES/*)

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
want.update({f'pcsx2/resources/{f}': h for f, h in lock['armsx2_resources']['sha256'].items()})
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
# Steam's archive (1 GB), libraries and helpers.
rm /work/rootfs/opt/ktr2/steam-seed.tar.gz /work/rootfs/opt/ktr2/steam-seed.tar.gz.sha256 \
    /work/rootfs/ktr2-panvk-runtime-20261106.tar.gz
rm -r /work/rootfs/opt/ktr2/steam-deps /work/rootfs/usr/bin/steamos-polkit-helpers
rm /work/rootfs/usr/sbin/ktr2-steam-{client,seed-install,storage} /work/rootfs/usr/bin/steamos-session-select \
    /work/rootfs/usr/bin/mangoapp /work/rootfs/etc/ktr2/{weston.ini,auto-format-steam-tail}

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
exclude=()
for e in "${EXCLUDE[@]}"; do exclude+=(-o "Dpkg::Options::=--path-exclude=$e"); done
{
    in_root "${apt[@]}" update
    # shellcheck disable=SC2086
    in_root "${apt[@]}" purge -y --autoremove $UNUSED
    # shellcheck disable=SC2086
    in_root "${apt[@]}" -o "Dpkg::Options::=--path-exclude=$FONTS/*" \
        -o "Dpkg::Options::=--path-include=$FONTS/NotoSans-Black.ttf" \
        -o "Dpkg::Options::=--path-include=$FONTS/NotoSans-SemiCondensed.ttf" \
        "${exclude[@]}" -o 'Dpkg::Options::=--path-include=/usr/share/doc/*/copyright' \
        install -y --no-install-recommends $PACKAGES
    # The base system's packages are older than the snapshot, Mesa by two years.
    in_root "${apt[@]}" "${exclude[@]}" -o 'Dpkg::Options::=--path-include=/usr/share/doc/*/copyright' \
        -o Dpkg::Options::=--force-confold dist-upgrade -y --no-install-recommends
    in_root "${apt[@]}" purge -y --autoremove libllvm17t64 # of the old Mesa, marked as installed by hand
    in_root locale-gen zh_CN.UTF-8 en_US.UTF-8
} > /out/apt.log 2>&1 || { tail -30 /out/apt.log; exit 1; }
# The same files of the packages in the base system. Only locale-gen used i18n.
find "$R/usr/share/doc" -type f ! -name copyright -delete
find "$R"/usr/share/{man,info,lintian,i18n} -mindepth 1 -delete
find "$R/usr/share/locale" -name '*.mo' -delete
find "$R"/usr/share/{doc,locale} -mindepth 1 -type d -empty -delete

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
install -m 755 /repo/out/bin/es-de "$L/es-de/usr/bin/es-de" # with our menu entry, see build-es-de.sh
7z x -y -bso0 -bsp0 -o"$L/bin" "$retroarch" retroarch
for core in $(locked "*lock['cores']['sha256']"); do
    install -m 644 "/downloads/cores/${core}_libretro.so" "$L/cores/"
done
chmod 755 "$L/bin/retroarch"
chown -R 0:0 "$L"
ln -s /opt/ktr2-lite/bin/retroarch "$R/usr/local/bin/retroarch" # comes before Ubuntu's older one in PATH

python3 -m zipfile -e /downloads/PPSSPP.zip "$R/usr/share/ktr2-lite/"
python3 -m zipfile -e /downloads/Dolphin.zip "$R/usr/share/ktr2-lite/"
cp -r /downloads/pcsx2 "$R/usr/share/ktr2-lite/"
chown -R 0:0 "$R/usr/share/ktr2-lite"

step 'installing the overlays'
install -m 755 /repo/out/bin/ktr2-boostd /repo/out/bin/ktr2-inputd /repo/out/bin/ktr2-powerbuttond "$R/usr/sbin/"
install -m 644 /repo/out/bin/libktr2_es_idle.so "$R/usr/lib/aarch64-linux-gnu/"
# Zink asks for VK_EXT_multisampled_render_to_single_sampled on every image, and PanVK then reserves
# memory for all sample counts at once, about 30 times the image. Under another name Zink does not
# find the extension.
python3 - "$R"/usr/lib/aarch64-linux-gnu/libgallium-*.so <<'P'
import sys
name = b'VK_EXT_multisampled_render_to_single_sampled\0'
assert len(sys.argv) == 2, 'expected one libgallium'
with open(sys.argv[1], 'r+b') as f:
    data = f.read()
    assert data.count(name) == 1, 'libgallium has changed: check the memory use of ES-DE'
    f.seek(data.index(name))
    f.write(b'XX')
P
for overlay in rootfs-overlay rootfs-lite-overlay; do
cd "/repo/$overlay"
find . -type f ! -path ./etc/ktr2-local-login | while read -r f; do # that file disables the USB console
    mode=644
    case "$(head -n1 "$f")" in
        '#!'*python3) mode=755; python3 -c 'import ast, sys; ast.parse(sys.stdin.read())' < "$f" ;;
        '#!'*) mode=755; in_root busybox sh -n < "$f" ;;
    esac
    install -D -o 0 -g 0 -m "$mode" "$f" "$R/$f"
done
done
cd /
# ES-DE for ARM64 reads linuxarm/, not linux/, and their default emulators differ.
systems=systems/linuxarm/es_systems.xml
grep -qF ":/$systems" "$L/es-de/usr/bin/es-de" || { echo "ES-DE does not read $systems"; exit 1; }
python3 /repo/tools/build/es_systems.py "$L/es-de/usr/share/es-de/resources/$systems" \
    "$L/cores" "$R/etc/ktr2-lite/es_systems.xml" > /out/es-systems.txt
# Factory modules from the owner's device, see docs/DEVELOPMENT.md.
for m in mmqos-mt6878 sec-rng; do
    if [ -f "/downloads/modules/$m.ko" ]; then
        install -m 644 "/downloads/modules/$m.ko" "$R"/usr/lib/modules/*/extra/
    else
        echo "WARNING: downloads/modules/$m.ko is missing; the device will start more slowly"
    fi
done
ln -sfn /run/ktr2/localtime "$R/etc/localtime" # maintained by ktr2-timezone
ln -sfn /run/ktr2/timezone "$R/etc/timezone"

# Font caches record the times of the font directories, so set those first. Otherwise the caches
# would be invalid on the device and the fonts would be scanned again at start-up.
mtime=$(sed -E 's/(....)(..)(..)T(..)(..)(..)Z/\1-\2-\3 \4:\5:\6 UTC/' <<< "$SNAPSHOT")
[ -z "$(grep -rIl 'ktr2-steam-storage\|steam-seed' "$R/etc" "$R/usr/sbin" 2>/dev/null)" ] || { echo 'a file still refers to Steam storage'; exit 1; }
find /work/rootfs -xdev -newermt "$mtime" -exec touch -h -d "$mtime" {} +
in_root fc-cache -f -s
stale_fonts() { in_root fc-cache -s -v | grep ': caching' || true; }

step 'checking the result'
failed=0
fail() { echo "FAILED: $*"; failed=1; }
in_root dpkg-query -W -f '${Package}:${Architecture} ${Version}\n' | LC_ALL=C sort > /out/packages.txt
diff /repo/manifests/packages-lite.txt /out/packages.txt || fail 'the packages differ from manifests/packages-lite.txt'
session_path=$(sed -n 's/^export PATH=//p' "$R/usr/sbin/ktr2-game-mode")
[ "$(in_root env PATH="$session_path" bash -c 'command -v shutdown')" = /usr/local/bin/shutdown ] || fail 'ES-DE would find another shutdown'
in_root fc-match | grep -q '^NotoSans-SemiCondensed' || fail 'the default font has changed'
broken=$(find "$R/usr/share/libretro" -xtype l)
[ -z "$broken" ] || fail "broken links: $broken"
[ -z "$(in_root dpkg --audit)" ] || fail 'dpkg --audit'
in_root env LD_LIBRARY_PATH=/opt/ktr2/panvk/lib:/opt/ktr2/gamescope-runtime/lib/aarch64-linux-gnu bash -c '
    for f in /opt/ktr2-lite/es-de/usr/bin/es-de /opt/ktr2-lite/bin/retroarch /opt/ktr2-lite/cores/*.so \
            /opt/ktr2/panvk/lib/*.so /usr/bin/* /usr/sbin/* /usr/libexec/* /usr/libexec/bluetooth/* \
            /usr/lib/polkit-1/polkitd /usr/lib/aarch64-linux-gnu/*.so.* /usr/lib/aarch64-linux-gnu/{dri,gstreamer-1.0,pipewire-0.3,spa-0.2/*,NetworkManager/*}/*.so; do
        [ -f "$f" ] && ldd "$f" 2>/dev/null | sed -n "s|.*not found.*|$f: &|p"
    done; true' > /tmp/missing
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
pack() { # output, tar arguments...
    local out=$1; shift
    tar --format=posix --pax-option=delete=atime,delete=ctime --numeric-owner --sort=name --clamp-mtime --mtime="$mtime" -cf - "$@" | pigz -n > "/out/$out.part"
    mv "/out/$out.part" "/out/$out"
}
pack lite-rootfs.tar.gz --xattrs --xattrs-include='*' -C /work rootfs
install -m 755 /repo/device/lite-mount.sh /out/lite-mount.sh
cd /out
sha256sum lite-rootfs.tar.gz lite-mount.sh | tee SHA256SUMS
du -h lite-rootfs.tar.gz; du -sh /work/rootfs
[ "$failed" = 0 ] || { echo 'The archives were written, but a check FAILED.'; exit 1; }
step 'done'

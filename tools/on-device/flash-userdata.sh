# Replaces the system in the userdata partition by an image, from the running system, then restarts.
# Started by "ktr2.py flash-userdata". ERASES the installed system; see the safety rules in docs/DEVELOPMENT.md.
# Variables: URL, SUM (SHA-256 of userdata.simg), MODE=check|write. "check" writes nothing to the system.
set -e
L=/run/media/steam/lite; R=$L/rootfs; W=$L/flash
[ -x $R/usr/bin/python3 ] && grep -q " $R/proc " /proc/mounts || { echo 'the trial root must be running, see install-root'; exit 1; }
u=$(grep -lx PARTNAME=userdata /sys/class/block/*/uevent); [ "$(echo "$u" | wc -l)" = 1 ]
N=$(basename "$(dirname "$u")"); D=/dev/$N
case "$(readlink -f /sys/class/block/$N)" in /sys/devices/platform/soc/112b0000.ufshci/*) ;; *) echo 'not the internal storage'; exit 1 ;; esac
[ "$(blockdev --getsize64 $D)" -ge 17179869184 ]
grep -q "^$D / ext4 ro[, ]" /proc/mounts || { echo "$D is not the read-only system"; exit 1; }
# The data area of the Steam system starts at 16 GiB, that of this system at 4 GiB. Both are behind the image.
[ "$(losetup -nO OFFSET "$(findmnt -no SOURCE /run/media/steam | head -1)" | tr -d ' ')" -ge 4294967296 ]
c=$(cat /sys/class/power_supply/battery/capacity); [ "$c" -ge 40 ] || { echo "battery at $c %, at least 40 needed"; exit 1; }
mkdir -p $W; cp /run/ktr2/tools/flash-userdata.py $W/
if ! echo "$SUM  $W/userdata.simg" | sha256sum -c >/dev/null 2>&1; then
    python3 -c 'import shutil, sys, urllib.request
with urllib.request.urlopen(sys.argv[1], timeout=30) as r, open(sys.argv[2], "wb") as f: shutil.copyfileobj(r, f, 1 << 20)' "$URL/userdata.simg" $W/userdata.simg
fi
echo "target $D, battery $c %"
if [ "$MODE" = write ]; then
    touch /run/ktr2/no-respawn # stop the session, so that little runs while the system is replaced
    pkill -TERM -x es-de || true; pkill -TERM -x gamescope-wl || true; sleep 3
    sync
fi
# In its own session: it goes on if the console is lost.
: > $W/log
setsid chroot $R /usr/bin/python3 -I $W/flash-userdata.py $W/userdata.simg $SUM $D $MODE > $W/log 2>&1 < /dev/null &
p=$!
tail -n +1 -f --pid=$p $W/log
wait $p

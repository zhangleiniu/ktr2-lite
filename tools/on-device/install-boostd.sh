# Run through: tools/device/ktr2.py deploy-boostd
set -e
R=/run/media/steam/lite/rootfs; B=/run/media/steam/.ktr2/debug/before-boostd; W=$R/var/cache/ktr2-build; D=/usr/sbin/ktr2-boostd
mkdir -p $B $W; [ -e $B/ktr2-boostd ] || cp -p $D $B/ktr2-boostd
sed 's/\r$//' /run/ktr2/tools/ktr2_boostd.c > $W/boostd.c
chroot $R sh -c 'cd /var/cache/ktr2-build && gcc -O2 -Wall -Wextra -Wno-unused-result -D_FORTIFY_SOURCE=2 boostd.c -o boostd -ldl && strip boostd && ls -l boostd'
trap "sync; mount -o remount,ro /" EXIT
mount -o remount,rw /
pkill -TERM -x ktr2-boostd || true; sleep 1 # a replaced running binary blocks the read-only remount
cp $W/boostd $D.new; chmod 0755 $D.new; cmp $W/boostd $D.new; mv -f $D.new $D
sync; mount -o remount,ro /; trap - EXIT
setsid $D > /run/ktr2/boostd.log 2>&1 < /dev/null &
sleep 2; pgrep -a ktr2-boostd; cat /run/ktr2/boostd.log; grep ' / ' /proc/mounts | cut -c1-60

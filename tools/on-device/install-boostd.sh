# Installs the ktr2-boostd that tools/build/compile.sh made. Run through: tools/device/ktr2.py deploy-boostd
set -e
B=/run/media/steam/.ktr2/debug/before-boostd; N=/run/ktr2/tools/ktr2-boostd; D=/usr/sbin/ktr2-boostd
if ldd $N | grep 'not found'; then exit 1; fi
mkdir -p $B; [ -e $B/ktr2-boostd ] || cp -p $D $B/ktr2-boostd
trap "sync; mount -o remount,ro /" EXIT
mount -o remount,rw /
pkill -TERM -x ktr2-boostd || true; sleep 1 # a replaced running binary blocks the read-only remount
cp $N $D.new; chown 0:0 $D.new; chmod 0755 $D.new; cmp $N $D.new; mv -f $D.new $D
sync; mount -o remount,ro /; trap - EXIT
setsid $D > /run/ktr2/boostd.log 2>&1 < /dev/null &
sleep 2; pgrep -a ktr2-boostd; cat /run/ktr2/boostd.log; grep ' / ' /proc/mounts | cut -c1-60

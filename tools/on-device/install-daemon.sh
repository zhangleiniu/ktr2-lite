# Installs and restarts a daemon that tools/build/compile.sh made. Run through: tools/device/ktr2.py
# deploy-boostd, deploy-inputd or deploy-powerbuttond, which set NAME and ARGS.
set -e
P=ktr2-$NAME; B=/run/media/steam/.ktr2/debug/before-$NAME; N=/run/ktr2/tools/$P; D=/usr/sbin/$P
if ldd $N 2>&1 | grep 'not found'; then exit 1; fi
if [ -e /run/ktr2/sleeping ]; then echo 'the handheld is asleep; wake it first' >&2; exit 1; fi
mkdir -p $B; [ -e $B/$P ] || cp -p $D $B/$P
trap "sync; mount -o remount,ro /" EXIT
mount -o remount,rw /
busybox killall -TERM $P || true; sleep 1 # a replaced running binary blocks the read-only remount
cp $N $D.new; chown 0:0 $D.new; chmod 0755 $D.new; cmp $N $D.new; mv -f $D.new $D
[ $NAME != inputd ] || busybox killall -TERM $P || true # ktr2-rcS restarts it, by now from the old file
sleep 1
sync; mount -o remount,ro /; trap - EXIT
[ $NAME = inputd ] || setsid $D $ARGS > /run/ktr2/$NAME.log 2>&1 < /dev/null &
sleep 2; busybox pidof $P; cat /run/ktr2/$NAME.log; grep ' / ' /proc/mounts | cut -c1-60

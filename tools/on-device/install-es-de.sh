# Installs our ES-DE into the trial root and restarts the menu. The official program is kept as es-de.official.
# Run by ktr2.py deploy-es-de, which sets URL and SUM, or VARIANT=official to go back.
set -e
B=/run/media/steam/lite/rootfs/opt/ktr2-lite/es-de/usr/bin
[ -d $B ] || { echo 'no trial root'; exit 1; }
! pgrep -x retroarch >/dev/null || { echo 'a game is running'; exit 1; }
[ -e $B/es-de.official ] || cp -p $B/es-de $B/es-de.official
if [ "${VARIANT:-}" = official ]; then cp -p $B/es-de.official $B/es-de.new
else /bin/busybox wget -q -O $B/es-de.new "$URL/es-de"; echo "$SUM  $B/es-de.new" | sha256sum -c --quiet; fi
chmod 755 $B/es-de.new; mv $B/es-de.new $B/es-de; sync
P=$(pgrep -x es-de || true)
if [ -n "$P" ]; then # the session starts it again
    kill -TERM $P
    for i in $(seq 100); do [ -d /proc/$P ] || break; sleep 0.05; done; [ ! -d /proc/$P ] || kill -KILL $P
fi
for i in $(seq 40); do sleep 0.5; N=$(pgrep -x es-de) && [ "$N" != "$P" ] && break; done
sleep 12; echo "es-de $P -> $N"; sha256sum $B/es-de; grep VmRSS /proc/$N/status
grep -E 'Parsed configuration|Total game|startup time|Error' /run/media/steam/lite/home/ES-DE/logs/es_log.txt | head

# Prints the boot timeline (seconds since kernel start).
for i in $(seq 25); do pgrep -x es-de >/dev/null && grep -q "startup time" /run/media/steam/lite/home/ES-DE/logs/es_log.txt 2>/dev/null && break; sleep 1; done
cat /run/ktr2/boot-marks.log
now=$(date +%s.%N); up=$(cut -d' ' -f1 /proc/uptime)
for p in gamescope-wl Xwayland es-de; do q=$(pgrep -ox $p) && echo "$(awk '{print $22/100}' /proc/$q/stat) proc $p"; done
grep -E "startup time|Finished loading theme" /run/media/steam/lite/home/ES-DE/logs/es_log.txt | tail -2
echo "es-log-last $(python3 -c "import os,time;print(round(os.path.getmtime('/run/media/steam/lite/home/ES-DE/logs/es_log.txt')-time.time()+$up,1))")"
echo "-- deferred"; cat /run/ktr2/devices-deferred.log
echo "-- status"; cat /run/ktr2/game-session.status /run/ktr2/wifi.status /run/ktr2/memory.status /run/ktr2/audio.status 2>&1 | cut -c1-160
grep -o 'module end: path=lib/modules/[^ ]* rc=[^0]' /run/ktr2/boot.log | head; grep "handoff verified" /run/ktr2/boot.log | head -1
tail -3 /run/ktr2/audio.log | cut -c1-100; grep "amp profile" /run/ktr2/audio.log; cat /sys/bus/i2c/devices/6-0058/profile | head -5; echo "-- charger $(cat /sys/devices/platform/charger/sw_ovp_threshold /sys/devices/platform/charger/sw_jeita | tr "\n" " ")"

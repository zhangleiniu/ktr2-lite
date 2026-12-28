# Launches test games in the running session and samples the frame rate after the input boost has ended.
# usage: ktr2.py run steady.sh --upload scanout.py --upload pad.py --var GAMES="snes psp dc" --out <dir> --timeout 75
L=/run/media/steam/lite; R=$L/rootfs; [ -d $R ] || R=/ # no trial root
H=$L/home; C=$H/.config/retroarch/retroarch.cfg
cp $C /run/ktr2/ra.good2; sed -i '/^fps_show\|^fps_update_interval/d' $C; printf 'fps_show = "true"\nfps_update_interval = "20"\n' >> $C
tr '\0' '\n' < /proc/$(pgrep -x es-de)/environ | grep -E '^[A-Z_0-9]+=' > /run/ktr2/lite.env; chmod 644 /run/ktr2/lite.env
g() { # name core rom
 cat > $R/tmp/t.sh <<T
set -a; while IFS= read -r l; do export "\$l"; done < /run/ktr2/lite.env
exec retroarch -L /opt/ktr2-lite/cores/$2_libretro.so "$3"
T
 chroot $R setpriv --reuid=1000 --regid=1000 --clear-groups bash /tmp/t.sh > $L/ra-$1.log 2>&1 &
 sleep 11; for i in 1 2 3; do sleep 1; python3 /run/ktr2/tools/scanout.py /tmp/k$i.ppm >/dev/null
 echo "$1 $(sed -n 's/.*Freq: *\([0-9]*\)000, Volt.*/\1/p' /proc/gpufreqv2/gpufreq_status | head -1)MHz $(head -c 40 /proc/mtk_mali/gpu_utilization) cpu4=$(cat /sys/devices/system/cpu/cpufreq/policy4/scaling_cur_freq)"; done
 chroot $R sh -c "cd /tmp; for i in 1 2 3; do convert k\$i.ppm -rotate 270 -crop 400x60+1220+0 +repage k\$i.png & done; wait; convert k3.ppm -rotate 270 -resize 400x f.png; convert k1.png k2.png k3.png f.png -append k.jpg"
 echo "FILE:$1.jpg:$(base64 -w0 /tmp/k.jpg):END"; rm -f /tmp/k[123].* /tmp/f.png /tmp/k.jpg
 python3 /run/ktr2/tools/pad.py menu+wait0.3+start; sleep 1.5; pgrep -f '^retroarch ' >/dev/null && { echo "$1 still running"; pkill -TERM -f '^retroarch '; sleep 1; } # not -x: PPSSPP renames the process
}
e=$(pgrep -x es-de); kill -STOP $e; trap "kill -KILL $e" EXIT # the session starts it again; after SIGCONT it would act on the keys pressed in the games
case " ${GAMES:-snes psp dc} " in *" snes "*) g snes snes9x "$H/ROMs/snes/Super Boss Gaiden (Japan).zip";; esac
case " ${GAMES:-snes psp dc} " in *" psp "*) g psp ppsspp "$H/ROMs/psp/cube.elf";; esac
case " ${GAMES:-snes psp dc} " in *" dc "*) g dc flycast "$H/ROMs/dreamcast/240pSuite.cdi";; esac
cp /run/ktr2/ra.good2 $C; chown 1000:1000 $C; sleep 2; tail -8 /run/ktr2/boostd.log

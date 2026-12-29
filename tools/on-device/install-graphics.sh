# Installs our gamescope and PanVK next to the originals and restarts the session.
# Run by ktr2.py deploy-graphics, which sets URL and SUMS, or VARIANT=official to go back.
set -e
L=/run/media/steam/lite; B=$L/rootfs/usr/bin; P=$L/panvk27-dmabuf; C=$L/session.conf
[ -d $B ] || { echo 'no trial root'; exit 1; }
! pgrep -f '(^|/)retroarch ' >/dev/null || { echo 'a game is running'; exit 1; }
[ -e $B/gamescope.official ] || cp -p $B/gamescope $B/gamescope.official
if [ "${VARIANT:-}" = official ]; then
    cp -p $B/gamescope.official $B/gamescope.new
    if [ -e $C.before-dmabuf ]; then cp $C.before-dmabuf $C; else rm -f $C; fi
else
    mkdir -p $P/lib $P/icd; cd $P
    for f in gamescope libvulkan_panfrost.so; do /bin/busybox wget -q -O $f "$URL/$f"; done
    echo "$SUMS" | sha256sum -c --quiet
    mv gamescope $B/gamescope.new; mv libvulkan_panfrost.so lib/
    echo "{\"file_format_version\": \"1.0.0\", \"ICD\": {\"library_path\": \"$P/lib/libvulkan_panfrost.so\", \"api_version\": \"1.4.0\"}}" > icd/panfrost_icd.aarch64.json
    [ ! -e $C ] || grep -q KTR2_PANVK_DMABUF $C || cp $C $C.before-dmabuf
    cat > $C <<END
# Written by ktr2.py deploy-graphics: PanVK 27.0.0 and gamescope with DMA-BUF. "deploy-graphics --official" goes back.
if [ -r $P/lib/libvulkan_panfrost.so ]; then
    export VK_DRIVER_FILES=$P/icd/panfrost_icd.aarch64.json KTR2_PANVK_DMABUF=1
fi
END
fi
chmod 755 $B/gamescope.new; mv $B/gamescope.new $B/gamescope; sync
compositor() { for p in /proc/[0-9]*; do case "$(readlink $p/exe)" in */usr/bin/gamescope|*'/usr/bin/gamescope (deleted)') echo ${p#/proc/}; break ;; esac; done; }
E=$(pgrep -x es-de || true); G=$(compositor)
if [ -n "$G" ]; then # the session starts it again
    kill -TERM $G
    for i in $(seq 100); do [ -d /proc/$G ] || break; sleep 0.05; done; [ ! -d /proc/$G ] || kill -KILL $G
fi
N=; for i in $(seq 60); do sleep 0.5; N=$(pgrep -x es-de) && [ "$N" != "$E" ] && break; done
[ -n "$N" ] && [ "$N" != "$E" ] || { echo 'ES-DE did not start again'; exit 1; }
sleep 3; echo "ES-DE is back, gamescope $(sha256sum < /proc/$(compositor)/exe | cut -c1-12)"
tr '\0' '\n' < /proc/$N/environ | grep -E '^(VK_DRIVER_FILES|PANVK_KBASE_DRI3)='
grep -E 'DMA-BUF without' /run/ktr2/game-session.log | tail -1 || true

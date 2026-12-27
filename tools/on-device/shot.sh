# Captures what is on the panel. usage: run.ps1 -Script shot.sh -Upload scanout.py -OutDir <dir>
R=/run/media/steam/lite/rootfs
python3 /run/ktr2/tools/scanout.py /tmp/ktr2-shot.ppm && chroot $R convert /tmp/ktr2-shot.ppm -rotate 270 -resize "${WIDTH:-810}x" -quality 70 /tmp/ktr2-shot.jpg
echo "FILE:shot.jpg:$(base64 -w0 /tmp/ktr2-shot.jpg):END"; rm -f /tmp/ktr2-shot.*

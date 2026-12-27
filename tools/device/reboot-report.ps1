# Reboots the way the ES-DE menu does (shutdown -r now as UID 1000), then prints the boot timeline.
$ErrorActionPreference = 'Stop'
$cmd = @'
L=/run/media/steam/lite
tr "\0" "\n" < /proc/$(pgrep -x es-de)/environ | grep -E "^[A-Z_0-9]+=" > /run/ktr2/lite.env; chmod 644 /run/ktr2/lite.env
printf "%s\n" "set -a; while IFS= read -r l; do export \"\$l\"; done < /run/ktr2/lite.env" "sleep 1; exec shutdown -r now" > $L/rootfs/tmp/rb.sh
(setsid nohup chroot $L/rootfs setpriv --reuid=1000 --regid=1000 --clear-groups bash /tmp/rb.sh >/dev/null 2>&1 &)
echo queued
'@ -replace "`r", ''
& "$PSScriptRoot/serial.ps1" -TimeoutSec 20 -Command $cmd
& "$PSScriptRoot/boot-watch.ps1" -MaxSec 75 | Select-Object -Last 12
& "$PSScriptRoot/run.ps1" -Script "$PSScriptRoot/../on-device/boot-report.sh" -TimeoutSec 40

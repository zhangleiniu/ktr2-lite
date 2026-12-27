# Installs rootfs-lite-overlay/ into the lite root and device/lite-mount.sh next to it.
$ErrorActionPreference = 'Stop'
$repo = Resolve-Path "$PSScriptRoot/../.."
$tgz = [IO.Path]::GetTempFileName()
& "$env:SystemRoot\System32\tar.exe" -czf $tgz -C "$repo/rootfs-lite-overlay" etc usr -C "$repo/device" lite-mount.sh
if ($LASTEXITCODE) { throw 'tar failed' }
$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($tgz)); Remove-Item $tgz
$cmd = @'
set -e
L=/run/media/steam/lite; R=$L/rootfs; T=$(mktemp -d /run/ktr2/lite.XXXX)
echo __B64__ | base64 -d | tar -xzf - -C $T
cd $T
find . -type f | while read f; do
  sed -i 's/\r$//' $f; m=644
  case "$(head -c2 $f)" in '#!') /bin/busybox sh -n $f; m=755 ;; esac
  case $f in ./lite-mount.sh) d=$L/lite-mount.sh ;; *) d=$R/$f ;; esac
  mkdir -p $(dirname $d); cp $f $d.new; chown 0:0 $d.new; chmod $m $d.new; mv -f $d.new $d; echo "$m $f"
done
cd /; rm -r $T
H=$L/home; mkdir -p $H; chown 1000:1000 $H; chmod 755 $H
'@ -replace "`r", ''
& "$PSScriptRoot/serial.ps1" -TimeoutSec 40 -Command $cmd.Replace('__B64__', $b64)

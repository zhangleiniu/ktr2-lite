# Installs files from rootfs-overlay/ into the base system: backs up, checks syntax, writes atomically, verifies.
# usage: deploy-base.ps1 -Name <backup name> -Files etc/init.d/ktr2-rcS,usr/sbin/ktr2-wifi
# Never install the whole overlay: etc/ktr2-local-login disables the USB console login.
param([Parameter(Mandatory)][string]$Name, [Parameter(Mandatory)][string[]]$Files)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path "$PSScriptRoot/../../rootfs-overlay"
$tgz = [IO.Path]::GetTempFileName()
& "$env:SystemRoot\System32\tar.exe" -czf $tgz -C $root @Files
if ($LASTEXITCODE) { throw 'tar failed' }
$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($tgz)); Remove-Item $tgz
$cmd = @'
set -e
B=/run/media/steam/.ktr2/debug/before-__NAME__; T=/run/ktr2/deploy-__NAME__
mkdir -p $B $T
echo __B64__ | base64 -d | tar -xzf - -C $T
for f in __FILES__; do
  sed -i 's/\r$//' $T/$f
  case "$(head -c2 $T/$f)" in '#!') /bin/busybox sh -n $T/$f ;; esac
  if [ -e /$f ] && [ ! -e $B/$f ]; then mkdir -p $B/$(dirname $f); cp -p /$f $B/$f; fi
done
sync; echo backup-ok
trap "sync; mount -o remount,ro /" EXIT
mount -o remount,rw /
for f in __FILES__; do
  m=644; case "$(head -c2 $T/$f)" in '#!') m=755 ;; esac
  cp $T/$f /$f.new; chown 0:0 /$f.new; chmod $m /$f.new; cmp $T/$f /$f.new; mv -f /$f.new /$f
done
sync; mount -o remount,ro /; trap - EXIT
for f in __FILES__; do cmp $T/$f /$f; echo installed /$f; done
grep ' / ' /proc/mounts | cut -c1-60
'@ -replace "`r", '' -replace '__NAME__', $Name -replace '__FILES__', ($Files -join ' ')
& "$PSScriptRoot/serial.ps1" -TimeoutSec 40 -Command $cmd.Replace('__B64__', $b64)

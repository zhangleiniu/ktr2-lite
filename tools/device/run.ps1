# Runs a local shell script on the handheld as root, over the USB serial console.
# usage: run.ps1 -Script tools/on-device/x.sh [-Upload file,dir] [-Vars @{NAME='value'}] [-OutDir dir]
# Uploads go to /run/ktr2/tools. Blocks "FILE:name:base64:END" in the output are saved in OutDir.
param([Parameter(Mandatory)][string]$Script, [string[]]$Upload = @(), [hashtable]$Vars = @{},
      [string]$OutDir, [int]$TimeoutSec = 60)
$ErrorActionPreference = 'Stop'
$cmd = "mkdir -p /run/ktr2/tools`n"
foreach ($item in $Upload) {
    $full = (Resolve-Path $item).Path
    $tgz = [IO.Path]::GetTempFileName()
    & "$env:SystemRoot\System32\tar.exe" -czf $tgz -C (Split-Path $full) (Split-Path $full -Leaf)
    if ($LASTEXITCODE) { throw 'tar failed' }
    $cmd += "echo $([Convert]::ToBase64String([IO.File]::ReadAllBytes($tgz))) | base64 -d | tar -xzf - -C /run/ktr2/tools || exit 1`n"
    Remove-Item $tgz
}
foreach ($k in $Vars.Keys) { $cmd += "$k='$("$($Vars[$k])".Replace("'", "'\''"))'`n" }
$cmd += (Get-Content $Script -Raw) -replace "`r", ''
$r = (& "$PSScriptRoot/serial.ps1" -TimeoutSec $TimeoutSec -Command $cmd) -join "`n"
if ($OutDir) {
    New-Item -ItemType Directory -Force $OutDir | Out-Null
    foreach ($m in [regex]::Matches($r, '(?s)FILE:([\w.-]+):(.*?):END')) {
        [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $OutDir) $m.Groups[1].Value),
            [Convert]::FromBase64String(($m.Groups[2].Value -replace '\s', '')))
    }
}
$r -replace '(?s)FILE:([\w.-]+):.*?:END', '[$1]'

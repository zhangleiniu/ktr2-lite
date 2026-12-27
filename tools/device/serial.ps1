# Runs one shell command on the handheld through its USB serial console.
# The root password is read from the file named by $env:KTR2_PASSWORD_FILE, or from
# private/root-password.txt in this repository (ignored by git). It is never printed.
param([Parameter(Mandatory)][string]$Command, [int]$TimeoutSec = 30)
$ErrorActionPreference = 'Stop'
$dev = Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue |
    Where-Object InstanceId -match 'VID_1D6B&PID_0102' | Select-Object -First 1
if (-not $dev) { 'NO-CONSOLE'; exit 3 }
$name = [regex]::Match($dev.FriendlyName, 'COM\d+').Value
$p = [System.IO.Ports.SerialPort]::new($name, 115200)
$p.Encoding = [Text.Encoding]::UTF8; $p.ReadBufferSize = 4MB # the default 4 KB limits large outputs to 40 KB/s
$p.DtrEnable = $true; $p.RtsEnable = $true; $p.WriteTimeout = 3000
$p.Open()
function Wait-Text([string]$Pattern, [int]$Sec) {
    $buf = [Text.StringBuilder]::new(); $end = (Get-Date).AddSeconds($Sec)
    while ((Get-Date) -lt $end) {
        Start-Sleep -Milliseconds 50
        $new = $p.ReadExisting(); if (-not $new) { continue }
        $null = $buf.Append($new)
        # Every pattern is expected at the end, so large outputs are not searched again and again.
        $n = [Math]::Min(2000, $buf.Length)
        if ($buf.ToString($buf.Length - $n, $n) -match $Pattern) { break }
    }
    $buf.ToString()
}
try {
    $p.DiscardInBuffer()
    $p.Write("`r")
    $b = Wait-Text '(login:|Password:|[#\$] )\s*$' 8
    if ($b -match 'login:\s*$') { $p.Write("root`r"); $b = Wait-Text 'Password:\s*$' 6 }
    if ($b -match 'Password:\s*$') {
        $file = $env:KTR2_PASSWORD_FILE ? $env:KTR2_PASSWORD_FILE : "$PSScriptRoot/../../private/root-password.txt"
        $pw = (Get-Content $file -Raw).Trim()
        $p.Write("$pw`r")
        $b = Wait-Text '(incorrect|[#\$] )\s*$' 10
        if ($b -match 'incorrect') { 'LOGIN-FAILED'; exit 4 }
    }
    if ($b -notmatch '[#\$] \s*$') { "NO-PROMPT: $b"; exit 5 }
    # Base64 avoids quoting and echo problems; markers are split so the echo cannot match.
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Command))
    $p.Write("stty -echo cols 400`r"); $null = Wait-Text '[#\$] \s*$' 4
    $p.Write("echo KTR2'_BEGIN'; echo '")
    for ($i = 0; $i -lt $b64.Length; $i += 200) {
        $p.Write($b64.Substring($i, [Math]::Min(200, $b64.Length - $i))); Start-Sleep -Milliseconds 15
    }
    $p.Write("' | base64 -d | bash 2>&1; echo KTR2'_END' `$?`r")
    $out = Wait-Text 'KTR2_END \d+' $TimeoutSec
    $m = [regex]::Match($out, '(?s)KTR2_BEGIN\r?\n(.*?)KTR2_END (\d+)')
    if ($m.Success) { $m.Groups[1].Value -replace "`r", ''; "[remote exit $($m.Groups[2].Value)]" }
    else { "TIMEOUT-OR-PARTIAL:"; $out }
} finally { $p.Close() }

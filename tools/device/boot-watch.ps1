# Drains the USB console from the moment it appears until login is offered, so early boot never blocks on it.
param([int]$MaxSec = 110)
$t0 = Get-Date; $left = $false
while (((Get-Date) - $t0).TotalSeconds -lt $MaxSec) {
    $d = Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue | Where-Object InstanceId -match 'VID_1D6B&PID_0102' | Select-Object -First 1
    if (-not $d) { if (-not $left) { $left = $true; "gone +$([int]((Get-Date)-$t0).TotalSeconds)s" }; Start-Sleep -Milliseconds 200; continue }
    if (-not $left) { Start-Sleep -Milliseconds 200; continue }
    $p = [IO.Ports.SerialPort]::new([regex]::Match($d.FriendlyName, 'COM\d+').Value, 115200); $p.DtrEnable = $true
    try { $p.Open(); "open +$([int]((Get-Date)-$t0).TotalSeconds)s"; $b = ''
        while (((Get-Date) - $t0).TotalSeconds -lt $MaxSec) { Start-Sleep -Milliseconds 200; $b += $p.ReadExisting(); if ($b.Length -gt 4000) { $b = $b.Substring($b.Length - 200) }
            if ($b -match '(Password|login): *$') { "login +$([int]((Get-Date)-$t0).TotalSeconds)s"; return } } }
    catch { "port: $($_.Exception.Message)"; Start-Sleep -Milliseconds 300 } finally { $p.Dispose() }
}
'no login prompt'

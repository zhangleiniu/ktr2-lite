# Installs ktr2-lite on a KT-R2 with SP Flash Tool, from Windows.
# usage: powershell -ExecutionPolicy Bypass -File flash.ps1 -Upstream <folder> [-CheckOnly]
# <folder> is the unpacked KTR2-Q10-Steam-Linux-20261206, which contains SP Flash Tool and the kernel image.
# userdata.simg, init_boot_a.img and SHA256SUMS must be next to this script.
# Writes boot_a, init_boot_a and userdata, and nothing else. This ERASES all data on the handheld.
param([Parameter(Mandatory = $true)][string]$Upstream, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'

$tool = Join-Path (Resolve-Path $Upstream).Path 'spflash'
$scatter = Join-Path $tool 'MT6878-6g128-linux-steam-3part-20261206-scatter.xml'
$agent = Join-Path (Join-Path $tool 'download_agent') 'flash.xml'
$images = [ordered]@{
    boot_a      = Join-Path $tool 'boot_a_q10_6g128_linux_20261206.img'
    init_boot_a = Join-Path $PSScriptRoot 'init_boot_a.img'
    userdata    = Join-Path $PSScriptRoot 'userdata.simg'
}
$sums = @{ 'boot_a' = '2dc36dd56c50ef2746a4520cec2dd34f9e3c48576b058c251e3172cccc2c73d8' }
foreach ($line in Get-Content (Join-Path $PSScriptRoot 'SHA256SUMS')) {
    $sum, $name = $line -split '\s+', 2
    if ($name -eq 'init_boot_a.img') { $sums['init_boot_a'] = $sum }
    if ($name -eq 'userdata.simg') { $sums['userdata'] = $sum }
}

foreach ($file in @((Join-Path $tool 'SPFlashToolV6.exe'), $scatter, $agent) + $images.Values) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "File not found: $file" }
    if ($file -match '[^\x20-\x7e]') { throw "SP Flash Tool needs a path with English letters only: $file" }
}
Write-Host 'Checking the images ...'
foreach ($name in $images.Keys) {
    $hash = (Get-FileHash -LiteralPath $images[$name] -Algorithm SHA256).Hash.ToLower()
    if (-not $sums[$name] -or $hash -ne $sums[$name]) { throw "Wrong or damaged image for ${name}: $($images[$name])" }
    Write-Host "  $name OK"
}

$logs = Join-Path $PSScriptRoot 'logs'
New-Item -ItemType Directory -Force $logs | Out-Null
function Escape-Xml([string]$Text) { [Security.SecurityElement]::Escape($Text) }
$list = ($images.Keys | ForEach-Object { "        <pt name=`"$_`">$(Escape-Xml $images[$_])</pt>" }) -join "`r`n"
# WRITE-PARTITIONS takes the scatter file here. With flash.xml instead, the tool reports "GPT layout change".
$xml = @"
<?xml version='1.0' encoding='utf-8'?>
<cflashtool-config version="1.0">
  <general>
    <connect-args baud_rate="115200" timeout_ms="600000" com_port_name="" com_port_type="USB-PCIE" version="1.0" conn_stage="2nd DA">
      <flash-xml>$(Escape-Xml $agent)</flash-xml>
      <auth-file></auth-file>
      <cert-file></cert-file>
    </connect-args>
    <runtime-parameter checksum_level="1" log_channel="UART" system_os="WINDOWS" da_log_level="INFO" battery_status="1" version="1.0" initialize_dram="YES"/>
    <log-info clean_hours="720" log_path="$(Escape-Xml $logs)" version="1.0"/>
  </general>
  <commands>
    <WRITE-PARTITIONS version="1.0">
      <source-file version="1.0" file_type="LOCAL_FILE" file_name="$(Escape-Xml $scatter)"/>
      <flash_list>
$list
      </flash_list>
    </WRITE-PARTITIONS>
  </commands>
</cflashtool-config>
"@
$config = Join-Path $PSScriptRoot 'flash-config.xml'
[IO.File]::WriteAllText($config, $xml, (New-Object Text.UTF8Encoding $false))
[void][xml]$xml
if ($CheckOnly) { Write-Host "All files are fine. Nothing was written to the handheld. Configuration: $config"; exit 0 }

Write-Host "`nThis erases ALL data on the handheld, and Android will no longer start." -ForegroundColor Yellow
if ((Read-Host 'Type ERASE to continue') -cne 'ERASE') { Write-Host 'Cancelled.'; exit 1 }
Write-Host @'

1. Unplug the handheld. It can be on or off.
2. Wait until "scan device START" appears below.
3. Plug it in and hold the power button until it restarts. The tool takes over.
4. The tool may report a timeout after 120 s although everything was written.
   Then leave the handheld connected for 10 minutes before you start it.
If it reports "GPT layout change", stop: your handheld has another partition table.
Never use "Format All" or "Firmware Upgrade".

'@
Push-Location $tool
try { & (Join-Path $tool 'SPFlashToolV6.exe') -i $config | Out-Host; $code = $LASTEXITCODE } finally { Pop-Location }
Write-Host "SP Flash Tool ended with code $code. Logs: $logs"
exit $code

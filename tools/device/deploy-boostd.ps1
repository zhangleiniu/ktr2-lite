# Compiles ktr2_boostd.c in the lite root, installs it in the base system (backup kept) and restarts it.
$ErrorActionPreference = 'Stop'
& "$PSScriptRoot/run.ps1" -Script "$PSScriptRoot/../on-device/install-boostd.sh" `
    -Upload "$PSScriptRoot/../../src/bootstrap/ktr2_boostd.c" -TimeoutSec 50

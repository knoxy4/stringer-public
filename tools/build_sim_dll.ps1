# Builds stringer_sim.dll (release) and drops it in ue\Sim\, where SimBridge shadow-copies it at load (safe with the
# editor or game running). Takes the build lease in-process (released in finally): cargo needs no lease, but this
# keeps two DLL builds from racing and shows up on the THOR board.
#   Start-Process pwsh -ArgumentList '-NoProfile','-File','X:\STRINGER\tools\build_sim_dll.ps1' -WindowStyle Hidden
# Result: _scratch\simbuild\last.txt, cargo.log; prints the DLL's sha256.
param([string]$By = 'stringer-L2', [double]$EstMin = 4, [switch]$Test)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$cargo = Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'
$Lease = 'C:\Users\KNX\CAGED\tools\thor_lease.ps1'
$Out = Join-Path $Repo '_scratch\simbuild'
New-Item -ItemType Directory -Force $Out | Out-Null
$Log = Join-Path $Out 'cargo.log'
"started $(Get-Date -Format s)" | Set-Content (Join-Path $Out 'last.txt')
$code = 99
try {
    & $Lease hold build -By $By -For 'STRINGER stringer_sim.dll' -HolderPid $PID -TimeoutMin 60
    & $Lease renew build -By $By -EstMin $EstMin | Out-Null
    Push-Location (Join-Path $Repo 'sim')
    try {
        if ($Test) { & $cargo test --workspace --release *> "$Out\test.log"; if ($LASTEXITCODE -ne 0) { throw "cargo test failed" } }
        & $cargo build --release -p stringer_ffi *> $Log
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    if ($code -eq 0) {
        New-Item -ItemType Directory -Force (Join-Path $Repo 'ue\Sim') | Out-Null
        Copy-Item (Join-Path $Repo 'sim\target\release\stringer_sim.dll') (Join-Path $Repo 'ue\Sim\stringer_sim.dll') -Force
        "sha256 " + (Get-FileHash (Join-Path $Repo 'ue\Sim\stringer_sim.dll')).Hash | Add-Content (Join-Path $Out 'last.txt')
    }
}
finally {
    & $Lease release build -By $By | Out-Null
    "exit=$code finished $(Get-Date -Format s)" | Add-Content (Join-Path $Out 'last.txt')
}
exit $code

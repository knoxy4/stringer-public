# Compiles the StringerEditor target under the THOR build lease (held in-process, released in finally).
# Run in the background; a tool call dies at ~60 s:
#   Start-Process pwsh -ArgumentList '-NoProfile','-File','X:\STRINGER\tools\build_ue.ps1','-By','stringer-L3' -WindowStyle Hidden
# Result: X:\STRINGER\_scratch\build\last.txt (exit code) and build.log.
param([string]$By = 'stringer-L3', [string]$Target = 'StringerEditor', [double]$EstMin = 12)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$UE = 'X:\Epic Games\UE_5.8'
$Lease = 'C:\Users\KNX\CAGED\tools\thor_lease.ps1'
$Out = Join-Path $Repo '_scratch\build'
New-Item -ItemType Directory -Force $Out | Out-Null
$Log = Join-Path $Out 'build.log'
"started $(Get-Date -Format s) target=$Target" | Set-Content (Join-Path $Out 'last.txt')
$code = 99
try {
    & $Lease hold build -By $By -For "STRINGER UBT $Target" -HolderPid $PID -TimeoutMin 60
    & $Lease renew build -By $By -EstMin $EstMin | Out-Null
    & "$UE\Engine\Build\BatchFiles\Build.bat" $Target Win64 Development "-Project=$Repo\ue\Stringer.uproject" -WaitMutex -NoHotReloadFromIDE *> $Log
    $code = $LASTEXITCODE
}
finally {
    & $Lease release build -By $By | Out-Null
    "exit=$code finished $(Get-Date -Format s)" | Add-Content (Join-Path $Out 'last.txt')
}
exit $code

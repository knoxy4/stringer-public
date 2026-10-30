# Snapshot ue\Content before an asset edit (and nightly). Keeps the newest 14.
#   tools\snap_content.ps1 -Lane L2
param([Parameter(Mandatory)][string]$Lane, [int]$Keep = 14)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$Src = Join-Path $Repo 'ue\Content'
$Root = 'X:\STRINGER_snap'
if (-not (Test-Path $Src)) { "nothing to snapshot"; exit 0 }
$Dst = Join-Path $Root ("{0}-{1}" -f (Get-Date -Format 'yyyyMMdd-HHmm'), $Lane)
robocopy $Src $Dst /E /NFL /NDL /NJH /NJS /R:1 /W:1 | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE)" }
Get-ChildItem $Root -Directory | Sort-Object Name -Descending | Select-Object -Skip $Keep | ForEach-Object {
    "pruning $($_.Name) (move to $Root\_to_delete, delete by hand)"
    New-Item -ItemType Directory -Force (Join-Path $Root '_to_delete') | Out-Null
    Move-Item $_.FullName (Join-Path $Root '_to_delete') -Force
}
"snapshot $Dst"

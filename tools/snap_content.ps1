# Snapshot ue\Content before an asset edit (and nightly). Keeps the newest 3 (it was 14, which at 11 GB each is 150 GB: D61). Only the folders we made or changed: Knox's Fab
# packs can be downloaded again and would cost 8 GB more per snapshot, so any other top-level folder is left out.
#   tools\snap_content.ps1 -Lane L2
param([Parameter(Mandatory)][string]$Lane, [int]$Keep = 3)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$Src = Join-Path $Repo 'ue\Content'
$Root = 'X:\STRINGER_snap'
if (-not (Test-Path $Src)) { "nothing to snapshot"; exit 0 }
$Dst = Join-Path $Root ("{0}-{1}" -f (Get-Date -Format 'yyyyMMdd-HHmm'), $Lane)
$Made = 'World', 'Anims', 'Audio', 'Characters', 'Cast', 'CAGED', 'Fab', 'Cine', 'Weapons', 'Lens'
$Skip = @(Get-ChildItem $Src -Directory | Where-Object { $Made -notcontains $_.Name } | ForEach-Object FullName)
robocopy $Src $Dst /E /XD @Skip /NFL /NDL /NJH /NJS /R:1 /W:1 | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE)" }
Get-ChildItem $Root -Directory | Where-Object Name -ne '_to_delete' | Sort-Object Name -Descending | Select-Object -Skip $Keep | ForEach-Object {
    "pruning $($_.Name) (move to $Root\_to_delete, delete by hand)"
    New-Item -ItemType Directory -Force (Join-Path $Root '_to_delete') | Out-Null
    Move-Item $_.FullName (Join-Path $Root '_to_delete') -Force
}
"snapshot $Dst"

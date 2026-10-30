# Keeps a play run's evidence in git: copies its small files (input log, result, shots, wire) from the run dir
# under _shots\play\ into runs\<Gate>\<stamp>\ (tracked; images and .pfm stay in _shots). G4.c and G6 need these
# logs and they can't be regenerated. run_stringer.ps1 -Mode play calls this when the game exits.
#   pwsh -NoProfile -File tools\keep_run.ps1 -Run _shots\play\<stamp> [-Gate play|g2|g4|g6]
param([Parameter(Mandatory)][string]$Run, [ValidateSet('play', 'g2', 'g4', 'g6')][string]$Gate = 'play', [string]$Name = '')
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$Run = (Resolve-Path $Run).Path
if (-not (Test-Path (Join-Path $Run 'input.jsonl'))) { throw "keep_run: no input.jsonl in $Run (did the day start?)" }
if (-not $Name) { $Name = Split-Path $Run -Leaf }
$Dst = Join-Path $Repo "runs\$Gate\$Name"
New-Item -ItemType Directory -Force $Dst | Out-Null
$kept = @()
foreach ($f in Get-ChildItem $Run -File | Where-Object { $_.Extension -in '.json', '.jsonl', '.txt' }) {
    Copy-Item $f.FullName (Join-Path $Dst $f.Name) -Force
    $kept += $f.Name
}
"kept $($kept.Count) files -> runs\$Gate\$Name ($($kept -join ', '))"
"commit them:  git add runs\$Gate\$Name; git commit -m `"run: $Gate $Name`""

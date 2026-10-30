# G0 print + grader packs for one capture: develop (unless -SkipDevelop) and build the pack for each develop setting.
# Throws on the first failing step and checks every output exists, so a half-built pack can't pass for a finished one.
#   pwsh -NoProfile -File tools\g0_pack.ps1 -Capture g0c [-SkipDevelop] [-Clip]
# No lease: CPU only (develop + Pillow). Outputs: _shots\look\<capture>\print[_dev_<setting>]\ and, with -Clip,
# _shots\clip\<capture>\clip[_dev_<setting>].mp4.
param([Parameter(Mandatory)][string]$Capture, [switch]$SkipDevelop, [switch]$Clip)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
Set-Location $Repo
$py = 'C:\Python313\python.exe'
$settings = [ordered]@{
    'dev'      = @()
    'dev_hard' = @('--out', 'dev_hard', '--set', 'SPREAD=1.5', '--set', 'BLACK_POINT=0.06')
    'dev_soft' = @('--out', 'dev_soft', '--set', 'SPREAD=2.3', '--set', 'BLACK_POINT=0.03')
}
function Run([string]$What, [string[]]$ArgList) {
    & $py @ArgList
    if ($LASTEXITCODE -ne 0) { throw "g0_pack: $What failed (exit $LASTEXITCODE)" }
}
$shots = "_shots\look\$Capture"
if (-not (Test-Path "$shots\meta.json")) { throw "g0_pack: no capture at $shots" }
foreach ($k in $settings.Keys) {
    if (-not $SkipDevelop) { Run "develop $k" (@('tools\develop.py', $shots) + $settings[$k]) }
    Run "contact_sheet $k" @('tools\contact_sheet.py', $shots, $k)
    $out = if ($k -eq 'dev') { "$shots\print" } else { "$shots\print_$k" }
    foreach ($f in 'contact_sheet.png', 'prints_4x6.pdf', 'grader_key.json') {
        if (-not (Test-Path "$out\$f")) { throw "g0_pack: missing $out\$f" }
    }
    $n = @(Get-ChildItem "$out\grader" -Filter *.png).Count
    if ($n -ne 24) { throw "g0_pack: $out\grader has $n images, want 24" }
    "ok       $k -> $out"
}
if ($Clip) {
    $clipDir = "_shots\clip\$Capture"
    foreach ($k in $settings.Keys) {
        if (-not $SkipDevelop) { Run "clip develop $k" (@('tools\develop.py', $clipDir, '--clip', '--iso', '800') + $settings[$k]) }
        $mp4 = if ($k -eq 'dev') { "$clipDir\clip.mp4" } else { "$clipDir\clip_$k.mp4" }
        if (-not (Test-Path $mp4)) { throw "g0_pack: missing $mp4" }
        "ok       clip $k -> $mp4"
    }
}
"g0_pack $Capture : complete"

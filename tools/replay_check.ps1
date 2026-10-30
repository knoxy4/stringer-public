# Proves a live UE run headless (EXECUTION_PLAN §2): replays its input log in stringer_bench and requires the same
# final hash and the same ShotResults UE recorded. Exit 0 only on an exact match.
#   pwsh -NoProfile -File tools\replay_check.ps1 -Run _scratch\playbot\<stamp>     a play/playbot run dir
#   pwsh -NoProfile -File tools\replay_check.ps1 -Log ue\Fixtures\playbot_seed1.jsonl   a committed fixture (CI)
# Checks: (1) the log is byte-canonical serde JSON (what `stringer_bench --log-out` writes); (2) `stringer_bench replay
# --log` succeeds and verifies the footer (final hash + shot digests); (3) its timeline's shots match the footer tick
# for tick; with -Run also (4) result.json's hash and (5) every field of every ShotResult in shots.json, replayed
# through the sim DLL built from the same source. No UE, no lease (cargo breaks quiet GPU: see CLAUDE.md).
param([string]$Run = '', [string]$Log = '', [string]$SimDir = '', [switch]$Dev)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
if (-not $SimDir) { $SimDir = Join-Path $Repo 'sim' }
if ($Run) { $Run = (Resolve-Path $Run).Path; $Log = Join-Path $Run 'input.jsonl' }
if (-not $Log -or -not (Test-Path $Log)) { throw "replay_check: no input log ($Log)" }
$Log = (Resolve-Path $Log).Path
$py = 'C:\Python313\python.exe'
$helper = Join-Path $PSScriptRoot 'replay_check.py'
$cargo = Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'
[string[]]$profileArgs = if ($Dev) { @() } else { @('--release') }
$profileDir = if ($Dev) { 'debug' } else { 'release' }
$tmp = Join-Path $Repo ("_scratch\replay\" + [IO.Path]::GetFileNameWithoutExtension($Log) + '-' + (Get-Date -Format 'HHmmss'))
New-Item -ItemType Directory -Force $tmp | Out-Null
$fail = 0
function Say([bool]$Ok, [string]$What) { "{0,-6} {1}" -f $(if ($Ok) { 'ok' } else { 'FAIL' }), $What; if (-not $Ok) { $script:fail++ } }

& $py $helper format $Log
Say ($LASTEXITCODE -eq 0) 'log is canonical (byte-compatible with stringer_bench)'
$footer = (& $py $helper footer $Log) | ConvertFrom-Json
Say ($null -ne $footer) "footer: ticks $($footer.ticks) hash $($footer.final_hash) shots $(@($footer.shots).Count)"

$timeline = Join-Path $tmp 'timeline.jsonl'
Push-Location $SimDir
$ErrorActionPreference = 'Continue'
try { $bench = & $cargo run -q @profileArgs -p stringer_bench '--' replay --log $Log --out $timeline 2>&1 | Out-String; $code = $LASTEXITCODE }
finally { Pop-Location; $ErrorActionPreference = 'Stop' }
$bench.Trim()
Say ($code -eq 0 -and $bench -match '\(verified\)') 'stringer_bench replay verified the footer'
if ($bench -match 'final_hash ([0-9a-f]{16}) shots (\d+)') {
    Say ($Matches[1] -eq $footer.final_hash) "bench hash $($Matches[1]) == UE $($footer.final_hash)"
    Say ([int]$Matches[2] -eq @($footer.shots).Count) "bench shots $($Matches[2]) == UE $(@($footer.shots).Count)"
} else { Say $false 'bench printed no final_hash' }

if (Test-Path $timeline) {
    $tl = @(Get-Content $timeline | Where-Object { $_ -match '"shot"' } | ForEach-Object { $_ | ConvertFrom-Json })
    $same = $tl.Count -eq @($footer.shots).Count
    for ($i = 0; $same -and $i -lt $tl.Count; $i++) {
        $d = $footer.shots[$i]
        $same = ($tl[$i].shot[0] -eq $d[0]) -and ($tl[$i].t - 1 -eq $d[1]) -and ($tl[$i].shot[1] -eq $d[2])
    }
    Say $same "timeline shots (id, tick, score) == UE x$($tl.Count)"
}

if ($Run) {
    $res = Get-Content (Join-Path $Run 'result.json') -Raw | ConvertFrom-Json
    Say ($res.final_hash -eq $footer.final_hash -and $res.ticks -eq $footer.ticks) "result.json hash $($res.final_hash) ticks $($res.ticks)"
    $shots = Join-Path $Run 'shots.json'
    if (Test-Path $shots) {
        Push-Location $SimDir
        $ErrorActionPreference = 'Continue'
        try { & $cargo build -q @profileArgs -p stringer_ffi 2>&1 | Out-Null; $code = $LASTEXITCODE }
        finally { Pop-Location; $ErrorActionPreference = 'Stop' }
        $tdir = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { Join-Path $SimDir 'target' }
        $dll = Join-Path $tdir "$profileDir\stringer_sim.dll"
        if ($code -eq 0 -and (Test-Path $dll)) {
            Copy-Item $dll (Join-Path $tmp 'stringer_sim.dll') -Force    # private copy: the target file stays free
            & $py $helper shots --dll (Join-Path $tmp 'stringer_sim.dll') --log $Log --shots $shots
            Say ($LASTEXITCODE -eq 0) 'every ShotResult field == UE (DLL replay)'
        } else { Say $false "stringer_ffi build failed ($code)" }
    }
}
"replay_check $Log : $fail failed"
exit $fail

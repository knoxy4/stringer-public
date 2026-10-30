# Local CI (GitHub Actions is off since 2026-10-07): in a throwaway worktree of -Ref, runs
#   cargo fmt --check, cargo clippy -D warnings, cargo test (sim/), golden fixtures, check_data.py,
#   and (optional) replay of every committed live-run input log in ue\Fixtures\ via tools\replay_check.ps1.
# No UE, no lease (cargo breaks quiet GPU: run it in Window A or when nothing timed is queued).
#   pwsh -NoProfile -File tools\ci_local.ps1 [-Ref HEAD] [-Keep]
# Logs: _scratch\ci\<sha>\<step>.log. Exit code = number of failed steps.
param([string]$Ref = 'HEAD', [switch]$Keep)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
Set-Location $Repo
$cargo = Join-Path $env:USERPROFILE '.cargo\bin\cargo.exe'
$py = 'C:\Python313\python.exe'
$sha = (git rev-parse --short $Ref).Trim()
$wt = Join-Path $Repo ".wt\ci_$sha"
$logs = Join-Path $Repo "_scratch\ci\$sha"
New-Item -ItemType Directory -Force $logs | Out-Null
if (Test-Path $wt) { git worktree remove --force $wt | Out-Null }
git worktree add --detach $wt $Ref 2>&1 | Out-Null
$env:CARGO_TARGET_DIR = Join-Path $Repo '_scratch\ci_target'     # shared target dir: no cold rebuild per run
$fail = 0
function Step([string]$Name, [string]$Dir, [string]$Exe, [string[]]$ArgList) {
    $log = Join-Path $logs "$Name.log"
    Push-Location $Dir
    try { & $Exe @ArgList *> $log; $code = $LASTEXITCODE } finally { Pop-Location }
    "{0,-8} {1}" -f $(if ($code -eq 0) { 'ok' } else { "FAIL($code)" }), $Name
    if ($code -ne 0) { $script:fail++ }
}
if (Test-Path "$wt\sim\Cargo.toml") {
    Step 'fmt'    "$wt\sim" $cargo @('fmt', '--all', '--check')
    Step 'clippy' "$wt\sim" $cargo @('clippy', '--workspace', '--all-targets', '--', '-D', 'warnings')
    Step 'test'   "$wt\sim" $cargo @('test', '--workspace')
    if (Test-Path "$wt\sim\stringer_bench") {
        Step 'golden' "$wt\sim" $cargo @('run', '-q', '-p', 'stringer_bench', '--', 'golden', '--check')
    }
} else { "skip     sim (no sim/Cargo.toml at $sha)" }
# Live-run input logs (ue\Fixtures\*.jsonl): stringer_bench must replay each to its recorded hash + shots.
$fixtures = @(Get-ChildItem (Join-Path $wt 'ue\Fixtures') -Filter *.jsonl -ErrorAction SilentlyContinue)
if ($fixtures.Count -gt 0 -and (Test-Path "$wt\tools\replay_check.ps1") -and (Test-Path "$wt\sim\Cargo.toml")) {
    foreach ($f in $fixtures) {
        Step "replay_$($f.BaseName)" $wt 'pwsh' @('-NoProfile', '-File', "$wt\tools\replay_check.ps1", '-Log', $f.FullName, '-SimDir', "$wt\sim", '-Dev')
    }
} else { "skip     replay (no fixture logs at $sha)" }
Step 'data' $wt $py @('tools\check_data.py', 'data')
if (Test-Path "$wt\tools\test_gate_desk.py") { Step 'gate_desk' $wt $py @('tools\test_gate_desk.py') }
if (-not $Keep) { git worktree remove --force $wt 2>&1 | Out-Null }
"ci $sha : $fail failed (logs $logs)"
exit $fail

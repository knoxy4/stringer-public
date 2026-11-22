# Stringer launcher. Every agent -game mode goes through thor_lease submit with the gpu lease (the cop kills unleased
# agent -game runs after 45 s); asset-writing commandlets go through the editor lease. Prints the job id; read it back with
#   C:\Users\KNX\CAGED\tools\thor_lease.ps1 job -JobId <id> -Json
# Modes:
#   selftest   -game, 300 frames, sim DLL smoke test           log _scratch\run\selftest.log
#   lookshots  -game, 12 G0 stills -> _shots\look\<stamp>\    log _scratch\run\lookshots.log
#   lookclip   -game, 10 s G0 clip  -> _shots\clip\<stamp>\   log _scratch\run\lookclip.log
#   simview    -game on L_Block01: the sim DLL drives puppets, raw frames per stage -> _shots\simview\<stamp>\
#   playbot    -game on L_Block01, headless test of play: scripted KBM through the player input path, ~8 frames over
#              -Ticks (default 5400 = 3 sim min) -> _scratch\playbot\<stamp>\ (input.jsonl, shots, vf checks).
#              Then: tools\replay_check.ps1 -Run <that dir>. -Darkroom passes -StringerDarkroom (agent test of the
#              post-sim darkroom/wire before G0; without it the run ends on the locked screen, as Knox's play does).
#   play       KNOX ONLY. The game on L_Block01 with keyboard and mouse, real time, until the day ends or Esc.
#              Started directly (no lease, no submit) and WITHOUT the agent markers (-abslog/-log/-ResX/-ExecCmds),
#              so the GPU cop treats it as Knox's own launch. Agents must never run this mode: use playbot.
#              Output -> _shots\play\<stamp>\ (input.jsonl replays with tools\replay_check.ps1 -Run <dir>). The launcher
#              waits for the game, then tools\keep_run.ps1 copies the logs into runs\<-Gate>\<stamp>\ (tracked).
#              -G2 <i>: G2 run i of 5. The seed comes from the sealed set and is never shown; the T-60 s prompt is on;
#              press M. Evidence -> runs\g2\run<i>-<stamp>\. Score all five: stringer_bench g2 --log <each input.jsonl>.
#              -SeedSet g2r1|g2r2: a G2 retune cycle's fresh seeds. -Gate g4|g6 -Slot <i>: a G4/G6 run on sealed seed i
#              (tools\g2_seal.py --gate <gate>), never shown. Evidence -> runs\<gate>\run<i>-<stamp>\. tools\gate_desk.py
#              launches all of these. -Darkroom (free play only): open the darkroom before G0 has its verdict (S18).
#              tools\play.cmd is this mode on a double-click. From the Claude app's terminal the cop counts it as an agent run.
#              Controls: WASD move, mouse look, C crouch, Z prone, wheel focus, Q/E aperture, R/F shutter,
#              T/G ISO, [ ] focal, LMB shutter, hold Alt + mouse X roll, V/B floor link up/down, Enter extract
#              (at the safehouse), H cycle film hide spot, hold Tab map and keys, Esc quit.
#   greybox    commandlet: Scripts\build_greybox.py builds /Game/World/L_LookTest (the dressed G0 street, D33)
#   retarget   commandlet: Scripts\retarget_mh_anims.py writes /Game/Anims/MH (run before greybox on a fresh Content)
#   block01    commandlet: Scripts\build_block01.py builds /Game/World/L_Block01 from data\map\block01.grid.json
#   cast       full editor, tools\build_cast.ps1: cast specs preset:role:height_cm:build named by -Only, into /Game/Cast/Built (about 5 min each)
#   casttest   commandlet: Scripts\build_cast_test.py builds /Game/Cast/L_CastTest with the preset named by -Only
#   perfcrowd  commandlet: Scripts\build_perf_crowd.py builds /Game/World/Perf/L_PerfCrowd, the G0 street with the crowd of 32
#   perfaudit  tools\perf_sweep.ps1 under one gpu lease: one -game process per setting at 1440p -> _scratch\perf\<stamp>\report.md.
#              Timings need a quiet GPU and Window B (06:00-07:00), so it refuses anywhere else unless -Smoke, which takes
#              the lease without waiting for quiet and marks the report as not timings. -Only a,b runs those settings.
param(
    [Parameter(Mandatory)][ValidateSet('selftest', 'lookshots', 'lookclip', 'greybox', 'retarget', 'block01', 'simview', 'playbot', 'play', 'cast', 'casttest', 'perfcrowd', 'perfaudit')][string]$Mode,
    [string]$By = 'stringer-L1',
    [string]$Stamp = (Get-Date -Format 'yyyyMMdd-HHmmss'),
    [switch]$RequireSim,
    [string]$ExpectHash = '',      # selftest: the hash `stringer_bench run --seed 1 --ticks 300` prints
    [uint64]$Seed = 1,
    [int]$Ticks = 0,               # 0 = the mode's default
    [string]$Map = '/Game/World/L_LookTest',
    [switch]$Darkroom,
    [ValidateSet('play', 'g4', 'g6')][string]$Gate = 'play',   # play: which runs\<gate>\ folder keeps the evidence
    [int]$G2 = 0,                  # play: G2 run i (1-5). Seed from tools\g2_seal.py (never printed), G2 prompt on
    [ValidateSet('g2', 'g2r1', 'g2r2')][string]$SeedSet = 'g2',   # play -G2: which sealed set (retune cycles get fresh seeds)
    [int]$Slot = 0,                # play -Gate g4|g6: sealed seed i of that gate (never printed)
    [switch]$G2Prompt,             # playbot: turn the G2 prompt on (agent test of the prompt and marker path)
    [switch]$Again,                # playbot: press R on the desk's marks once, so the day runs twice in one process
    [switch]$Tour,                 # playbot: burn the roll, door, roof and back, home, Enter, with a vf_t screenshot at each prompt
    [switch]$Smoke,                # perfaudit: outside Window B, and not a timing
    [string[]]$Only = @(),         # perfaudit: just these settings. cast: these presets
    [string]$GameArgs = ''         # appended to the game's command line as it is (agent test switches such as -StringerHat=...)
)
$ErrorActionPreference = 'Stop'
$Only = @($Only | ForEach-Object { $_ -split ',' })    # pwsh -File hands over "a,b" as one string
$Repo = Split-Path $PSScriptRoot -Parent
$Bin = 'X:\Epic Games\UE_5.8\Engine\Binaries\Win64'
$Lease = 'C:\Users\KNX\CAGED\tools\thor_lease.ps1'
$Proj = "$Repo\ue\Stringer.uproject"
$Logs = Join-Path $Repo '_scratch\run'
New-Item -ItemType Directory -Force $Logs | Out-Null
$Log = Join-Path $Logs "$Mode.log"
$Game = "`"$Proj`" $Map -game -windowed -ResX=1280 -ResY=720 -nosound -unattended -nosplash -benchmark -fps=240 -abslog=`"$Log`""
$Block = '/Game/World/L_Block01'
# A scene capture doesn't feed the texture streamer and the look runs' main view sits elsewhere, so load every mip (D33).
$FullMips = '-ini:Engine:[ConsoleVariables]:r.TextureStreaming=0'
if ($Mode -eq 'play') {
    if ($env:CLAUDECODE -or $env:CLAUDE_CODE_ENTRYPOINT) { throw "play is Knox's own launch; agents run playbot (see header)" }
    $Dir = "$Repo\_shots\play\$Stamp"
    $T = if ($Ticks -gt 0) { " -StringerSimTicks=$Ticks" } else { '' }
    $Extra = ''
    $Keep = @{ Gate = $Gate }
    if ($G2 -gt 0) {
        $Seed = [uint64](& 'C:\Python313\python.exe' "$PSScriptRoot\g2_seal.py" seed $G2 --gate $SeedSet)
        if ($LASTEXITCODE -ne 0) { throw "play: no sealed G2 seed $G2 (tools\g2_seal.py seal --gate $SeedSet, then commit its commitment.txt)" }
        $Extra = ' -StringerG2'
        $Keep = @{ Gate = 'g2'; Name = "run$G2-$Stamp" }
    } elseif ($Gate -ne 'play') {
        if ($Slot -le 0) { throw "play: -Gate $Gate needs -Slot <i>: gate seeds are hidden (tools\gate_desk.py launches these)" }
        $Seed = [uint64](& 'C:\Python313\python.exe' "$PSScriptRoot\g2_seal.py" seed $Slot --gate $Gate)
        if ($LASTEXITCODE -ne 0) { throw "play: no sealed $Gate seed $Slot (tools\g2_seal.py seal --gate $Gate, then commit its commitment.txt)" }
        $Keep = @{ Gate = $Gate; Name = "run$Slot-$Stamp" }
    }
    if ($Keep.Gate -eq 'play') { $Extra += ' -StringerProofs' + $(if ($Darkroom) { ' -StringerDarkroom' } else { '' }) }
    $A = "`"$Proj`" $Block -game -windowed -StringerPlay -StringerSimSeed=$Seed$T$Extra -StringerOut=`"$Dir`""
    $proc = Start-Process "$Bin\UnrealEditor.exe" -ArgumentList $A -WorkingDirectory $Repo -PassThru
    $what = if ($G2 -gt 0) { "G2 run $G2 (seed sealed)" } elseif ($Gate -ne 'play') { "$Gate run $Slot (seed sealed)" } else { "seed $Seed" }
    "play: started ($what), output $Dir. This window waits for the game, then keeps the run's evidence."
    $proc.WaitForExit()
    # R on the marks screen runs the day again into <dir>-r<N>: keep every go.
    $Goes = @(Get-ChildItem (Split-Path $Dir) -Directory -Filter "$Stamp*" | Where-Object { Test-Path (Join-Path $_.FullName 'input.jsonl') })
    if ($Goes.Count -eq 0) { "play: no input.jsonl in $Dir (quit before the day started?); nothing kept" }
    foreach ($g in $Goes) {
        if ($g.Name -eq $Stamp) { & "$PSScriptRoot\keep_run.ps1" -Run $g.FullName @Keep }
        else { & "$PSScriptRoot\keep_run.ps1" -Run $g.FullName -Gate $Keep.Gate }
    }
    exit 0
}
switch ($Mode) {
    'selftest'  { $Exe = "$Bin\UnrealEditor.exe"; $Kind = 'gpu'; $Est = 3
                  if ($Ticks -le 0) { $Ticks = 300 }
                  $Args_ = "$Game -StringerSelfTest -StringerSimSeed=$Seed -StringerSimTicks=$Ticks" +
                      $(if ($RequireSim -or $ExpectHash) { ' -StringerRequireSim' } else { '' }) +
                      $(if ($ExpectHash) { " -StringerExpectHash=$ExpectHash" } else { '' }) }
    'lookshots' { $Exe = "$Bin\UnrealEditor.exe"; $Kind = 'gpu'; $Est = 8
                  # 960 Hz: at 240 a slow shutter's blur shows as discrete slices (D33).
                  $Dir = "$Repo\_shots\look\$Stamp"; $Args_ = ($Game -replace '-fps=240', '-fps=960') + " $FullMips -StringerLookShots -StringerFps=960 -StringerOut=`"$Dir`"" }
    'lookclip'  { $Exe = "$Bin\UnrealEditor.exe"; $Kind = 'gpu'; $Est = 15
                  $Dir = "$Repo\_shots\clip\$Stamp"; $Args_ = "$Game $FullMips -StringerLookClip -StringerOut=`"$Dir`"" }
    'simview'   { $Exe = "$Bin\UnrealEditor.exe"; $Kind = 'gpu'; $Est = 10
                  if ($Ticks -le 0) { $Ticks = 300 }
                  $Dir = "$Repo\_shots\simview\$Stamp"
                  $Args_ = ($Game -replace [regex]::Escape($Map), $Block) -replace '-fps=240', '-fps=30'
                  $Args_ = "$Args_ -StringerSimView -StringerSimSeed=$Seed -StringerSimTicks=$Ticks -StringerOut=`"$Dir`"" }
    'playbot'   { $Exe = "$Bin\UnrealEditor.exe"; $Kind = 'gpu'; $Est = 10
                  if ($Ticks -le 0) { $Ticks = 5400 }
                  $Dir = "$Repo\_scratch\playbot\$Stamp"
                  $Args_ = ($Game -replace [regex]::Escape($Map), $Block) -replace '-fps=240', '-fps=30'
                  $Args_ = "$Args_ -StringerPlay -StringerPlayBot -StringerSimSeed=$Seed -StringerSimTicks=$($Ticks + 30) -StringerOut=`"$Dir`"" + $(if ($Darkroom) { ' -StringerDarkroom' } else { '' }) + $(if ($G2Prompt) { ' -StringerG2' } else { '' }) + $(if ($Tour) { ' -StringerBotTour' } else { '' }) + ' -StringerProofs' + $(if ($Again) { ' -StringerBotAgain' } else { '' }) }
    'block01'   { $Exe = "$Bin\UnrealEditor-Cmd.exe"; $Kind = 'editor'; $Est = 6
                  $Args_ = "`"$Proj`" -run=pythonscript -script=`"$Repo/ue/Scripts/build_block01.py`" -unattended -nosplash -nullrhi -abslog=`"$Log`"" }
    'greybox'   { $Exe = "$Bin\UnrealEditor-Cmd.exe"; $Kind = 'editor'; $Est = 6
                  $Args_ = "`"$Proj`" -run=pythonscript -script=`"$Repo/ue/Scripts/build_greybox.py`" -unattended -nosplash -nullrhi -abslog=`"$Log`"" }
    'retarget'  { $Exe = "$Bin\UnrealEditor-Cmd.exe"; $Kind = 'editor'; $Est = 4
                  $Args_ = "`"$Proj`" -run=pythonscript -script=`"$Repo/ue/Scripts/retarget_mh_anims.py`" -unattended -nosplash -nullrhi -abslog=`"$Log`"" }
    'cast'      { $Exe = (Get-Command pwsh).Source; $Kind = 'editor'
                  if (-not $Only.Count) { throw "cast: -Only <presets> (ue\Scripts\build_cast.py)" }
                  $Est = 6 * $Only.Count
                  $Args_ = "-NoProfile -File `"$PSScriptRoot\build_cast.ps1`" -Names $($Only -join ',')" }
    'casttest'  { $Exe = "$Bin\UnrealEditor-Cmd.exe"; $Kind = 'editor'; $Est = 3
                  $Args_ = "`"$Proj`" -run=pythonscript -script=`"$Repo/ue/Scripts/build_cast_test.py $($Only -join ' ')`" -unattended -nosplash -nullrhi -abslog=`"$Log`"" }
    'perfcrowd' { $Exe = "$Bin\UnrealEditor-Cmd.exe"; $Kind = 'editor'; $Est = 6
                  # A commandlet can't re-create a map asset it can see, and this one is always a fresh copy of the street.
                  Remove-Item "$Repo\ue\Content\World\Perf\L_PerfCrowd.umap" -ErrorAction SilentlyContinue
                  $Args_ = "`"$Proj`" -run=pythonscript -script=`"$Repo/ue/Scripts/build_perf_crowd.py`" -unattended -nosplash -nullrhi -abslog=`"$Log`"" }
    'perfaudit' { $Exe = (Get-Command pwsh).Source; $Kind = 'gpu'
                  if (-not $Smoke -and (Get-Date).Hour -ne 6) { throw "perfaudit: timings run in Window B (06:00-07:00); -Smoke for anything else" }
                  $Est = if ($Only.Count) { 3 * $Only.Count } else { 33 }
                  $Tag = if ($Smoke) { "$Stamp-smoke" } else { $Stamp }
                  $Args_ = "-NoProfile -File `"$PSScriptRoot\perf_sweep.ps1`" -Out `"$Repo\_scratch\perf\$Tag`"" + $(if ($Smoke) { ' -Smoke' } else { '' }) + $(if ($Only.Count) { " -Only $($Only -join ',')" } else { '' }) }
}
$Quiet = if ($Mode -eq 'perfaudit' -and -not $Smoke) { @{} } else { @{ NoQuiet = $true } }
if ($GameArgs) { $Args_ = "$Args_ $GameArgs" }
& $Lease submit $Kind -By $By -Exe $Exe -ArgList $Args_ -WorkDir $Repo -For "STRINGER $Mode" -EstMin $Est @Quiet -Json

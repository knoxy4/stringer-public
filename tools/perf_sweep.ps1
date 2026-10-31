# perfaudit's sweep: one -game process per setting, so each starts from empty render target pools. Run it through
#   tools\run_stringer.ps1 -Mode perfaudit [-Smoke] [-Only a,b]
# which holds the gpu lease over the whole sweep. Writes <Out>\<setting>.json and .log, sweep.json, then the table to report.md.
param(
    [Parameter(Mandatory)][string]$Out,
    [switch]$Smoke,
    [string]$Only = ''              # comma-separated: pwsh -File can't pass an array
)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$Editor = 'X:\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe'
$Proj = "$Repo\ue\Stringer.uproject"
$Map = '/Game/World/Perf/L_PerfCrowd'
$TimeoutSec = 1200
# Past the right edge of the desktop: this is the G0 street, and it must not sit on Knox's screen before he judges (S13).
Add-Type -AssemblyName System.Windows.Forms
$OffScreenX = ([System.Windows.Forms.Screen]::AllScreens | ForEach-Object { $_.Bounds.Right } | Measure-Object -Maximum).Maximum + 200
$Vars = '[ConsoleVariables]:r.VSync=0,[ConsoleVariables]:t.MaxFPS=0'
$Settings = [ordered]@{
    forced32 = @{ Args = '-StringerPerfLod=forced' }                        # everyone at full detail, as the look runs force it
    auto32   = @{ Args = '' }                                               # the main view drives LOD, as play would
    groom15m = @{ Args = '-StringerPerfGroomCullCm=1500' }                  # auto, grooms off beyond 15 m
    groom8m  = @{ Args = '-StringerPerfGroomCullCm=800' }
    cards32  = @{ Args = ''; Vars = '[ConsoleVariables]:r.HairStrands.Strands=0' }     # auto, no strands anywhere
    nodf32   = @{ Args = ''; Vars = '[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=False,[ConsoleVariables]:r.DistanceFieldAO=0' }
    ss1x32   = @{ Args = '-StringerPerfCaptureWidth=900' }                  # a 1800x1200 render, what 1x supersampling would cost
    fullmips = @{ Args = ''; Vars = '[ConsoleVariables]:r.TextureStreaming=0' }     # auto, every texture at full size, as the look runs load them
    street8  = @{ Args = '-StringerPerfLod=forced -StringerPerfFigures=8' } # the street as G0 saw it
    empty0   = @{ Args = '-StringerPerfFigures=0' }                         # the world alone
    auto32b  = @{ Args = '' }                                               # auto again: how far two runs of one setting differ
    passes   = @{ Args = '-StringerPerfCsv'; Vars = '[ConsoleVariables]:r.GPUCsvStatsEnabled=1' }   # auto, with the GPU's passes named
}
function GpuUsedMb { [int](& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | Select-Object -First 1) }

New-Item -ItemType Directory -Force $Out | Out-Null
$Csv = "$Repo\ue\Saved\Profiling\CSV"
$Idle = GpuUsedMb
$Rows = @()
foreach ($Name in $Settings.Keys) {
    if ($Only -and ($Only -split ',') -notcontains $Name) { continue }
    $S = $Settings[$Name]
    $V = if ($S.Vars) { "$Vars,$($S.Vars)" } else { $Vars }
    $Log = "$Out\$Name.log"
    $A = "`"$Proj`" $Map -game -windowed -ResX=2560 -ResY=1440 -WinX=$OffScreenX -WinY=0 -ForceRes -nosound -unattended -nosplash -abslog=`"$Log`" -ini:Engine:$V -StringerPerfAudit -StringerPerfName=$Name -StringerOut=`"$Out`" $($S.Args)"
    $Before = if (Test-Path $Csv) { @(Get-ChildItem $Csv -Filter *.csv | ForEach-Object Name) } else { @() }
    "$(Get-Date -Format HH:mm:ss) $Name"
    $T0 = Get-Date
    $P = Start-Process $Editor -ArgumentList $A -WorkingDirectory $Repo -PassThru
    $Peak = 0
    while (-not $P.HasExited) {
        $Peak = [Math]::Max($Peak, (GpuUsedMb))
        if (((Get-Date) - $T0).TotalSeconds -gt $TimeoutSec) { Stop-Process -Id $P.Id -Force; "  killed after $TimeoutSec s" }
        Start-Sleep -Seconds 2
    }
    $Ok = Test-Path "$Out\$Name.json"
    "  $([int]((Get-Date) - $T0).TotalSeconds) s, json=$Ok, nvidia-smi peak $Peak MB (idle $Idle)"
    if (Test-Path $Csv) {
        Get-ChildItem $Csv -Filter *.csv | Where-Object { $Before -notcontains $_.Name } | Select-Object -First 1 | Move-Item -Destination "$Out\$Name.csv" -Force
    }
    $Rows += @{ name = $Name; nvidia_smi_peak_mb = $Peak; seconds = [int]((Get-Date) - $T0).TotalSeconds; ok = $Ok }
}
@{ smoke = [bool]$Smoke; started = (Get-Date -Format s); head = (git -C $Repo rev-parse --short HEAD); nvidia_smi_idle_mb = $Idle; runs = $Rows } | ConvertTo-Json -Depth 4 | Set-Content "$Out\sweep.json"
& 'C:\Python313\python.exe' "$PSScriptRoot\perf_report.py" $Out
exit $LASTEXITCODE

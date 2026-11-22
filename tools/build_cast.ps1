# The cast's MetaHuman builds (ue\Scripts\build_cast.py), one per editor session: a build leaks about 80 GB of commit and hangs on
# quit (CAGED, s089). Run it through tools\run_stringer.ps1 -Mode cast -Only Mateo:Army:168:medium,Ada:Civ:156:slim, which holds the
# editor lease over the chain. Each spec is preset:role:height_cm:build (D70); the build lands as /Game/Cast/Built/<preset><role>.
param([Parameter(Mandatory)][string]$Names)     # comma-separated: pwsh -File can't pass an array
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$Editor = 'X:\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe'
$Script = "$Repo\ue\Scripts\build_cast.py" -replace '\\', '/'
$Dir = "$Repo\_scratch\cast"
New-Item -ItemType Directory -Force $Dir | Out-Null
$QuitGraceSec, $TimeoutSec = 90, 2400
$Failed = 0
foreach ($Spec in $Names -split ',') {
    $Part = $Spec -split ':'
    if ($Part.Count -ne 4) { throw "cast spec '$Spec': want preset:role:height_cm:build" }
    $Name = ($Part[0] -replace '[^A-Za-z0-9]', '') + $Part[1]
    $Txt = "$Dir\$Name.txt"
    Remove-Item $Txt -ErrorAction SilentlyContinue
    "$(Get-Date -Format HH:mm:ss) $Name"
    # An empty map: the project's startup map is the G0 street, and it must not come up on Knox's screen (S13).
    $A = "`"$Repo\ue\Stringer.uproject`" /Engine/Maps/Entry -ExecCmds=`"py $Script $($Part -join ' ')`" -nosplash -abslog=`"$Dir\$Name.log`""
    $P = Start-Process $Editor -ArgumentList $A -WorkingDirectory $Repo -PassThru
    $T0, $DoneAt = (Get-Date), $null
    while (-not $P.HasExited) {
        Start-Sleep -Seconds 10
        if (-not $DoneAt -and (Test-Path $Txt) -and (Select-String -Path $Txt -Pattern ' DONE$' -Quiet)) { $DoneAt = Get-Date }
        if ($DoneAt -and ((Get-Date) - $DoneAt).TotalSeconds -gt $QuitGraceSec) { "  quit hung, stopping it"; Stop-Process -Id $P.Id -Force; break }
        if (((Get-Date) - $T0).TotalSeconds -gt $TimeoutSec) { "  killed after $TimeoutSec s"; Stop-Process -Id $P.Id -Force; break }
    }
    if (Test-Path $Txt) { Get-Content $Txt | ForEach-Object { "  $_" } } else { "  no progress file" }
    if (-not ((Test-Path $Txt) -and (Select-String -Path $Txt -Pattern ' BUILT ' -Quiet))) { $Failed++ }
    Start-Sleep -Seconds 15
}
"cast: $Failed failed"
exit $Failed

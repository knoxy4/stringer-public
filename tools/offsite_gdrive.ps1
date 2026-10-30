# STRINGER offsite: ue\Content -> gdrive:STRINGER_offsite/content via rclone (git never holds Content, D2/D18).
# Skips re-downloadable engine template content (Characters\Mannequins comes from the UE 5.8 install).
# Drive's trash keeps replaced files 30 days. Remote "gdrive" is shared with CAGED's setup.
#   pwsh tools\offsite_gdrive.ps1 -DryRun     # what would move
#   pwsh tools\offsite_gdrive.ps1             # real sync (nightly, after snap_content)
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'
$Repo = Split-Path $PSScriptRoot -Parent
$rclone = (Get-Command rclone).Source
$args_ = @('sync', (Join-Path $Repo 'ue\Content'), 'gdrive:STRINGER_offsite/content',
    '--exclude', 'Characters/Mannequins/**', '--exclude', 'Developers/**', '--fast-list', '--stats-one-line', '-v')
if ($DryRun) { $args_ += '--dry-run' }
& $rclone @args_ 2>&1 | Select-Object -Last 3
exit $LASTEXITCODE

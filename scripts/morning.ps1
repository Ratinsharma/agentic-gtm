# Register with Task Scheduler. This script does not register itself and does not fetch.
param(
    [Parameter(Mandatory = $true)][string]$Book,
    [Parameter(Mandatory = $true)][string]$Pages,
    [Parameter(Mandatory = $true)][string]$Product
)
$today = Get-Date -Format "yyyy-MM-dd"
py -3 -m orchestrator.cli morning --book $Book --today $today --pages $Pages --product $Product
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Parameter reference: reports/PHASE_02B_HDR2_OWNER_RUNBOOK.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Server, [string]$Terminal, [string]$Symbol, [Parameter(Mandatory)][string]$Run, [ValidateSet('Pilot','Dev')][string]$Stage = 'Pilot',
    [string]$Window, [switch]$Ticks, [switch]$Resume, [string]$AuthorizeFull, [string]$Evidence, [string]$ApproveHistory,
    [string]$MandateId, [string]$RetentionRef, [string]$SourceZone)
. "$PSScriptRoot/common.ps1"
$arguments = @('acquire', "--root=$Root")
$arguments += "--server=$Server"
if ($Terminal) { $arguments += "--terminal=$Terminal" }
if ($Symbol) { $arguments += "--symbol=$Symbol" }
$arguments += @("--run=$Run", "--stage=$Stage")
if ($Window) { $arguments += "--window=$Window" }
if ($Ticks) { $arguments += '--ticks' }
if ($Resume) { $arguments += '--resume' }
if ($AuthorizeFull) { $arguments += "--authorize-full=$AuthorizeFull" }
if ($Evidence) { $arguments += "--evidence=$Evidence" }
if ($ApproveHistory) { $arguments += "--approve-history=$ApproveHistory" }
if ($Stage -eq 'Dev') {
    $arguments += @("--mandate-id=$MandateId", "--retention-ref=$RetentionRef", "--source-zone=$SourceZone")
}
Invoke-Winprep -Python $Python -Arguments $arguments

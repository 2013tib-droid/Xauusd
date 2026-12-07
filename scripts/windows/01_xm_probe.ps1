# Parameter reference: reports/PHASE_02B_HDR2_OWNER_RUNBOOK.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Server, [string]$Terminal, [string]$Symbol, [string]$Run, [switch]$Resume, [string]$ApproveHistory, [string]$Window)
. "$PSScriptRoot/common.ps1"
$arguments = @('probe', "--root=$Root")
$arguments += "--server=$Server"
if ($Terminal) { $arguments += "--terminal=$Terminal" }
if ($Symbol) { $arguments += "--symbol=$Symbol" }
if ($Run) { $arguments += "--run=$Run" }
if ($Window) { $arguments += "--window=$Window" }
if ($Resume) { $arguments += '--resume' }
if ($ApproveHistory) { $arguments += "--approve-history=$ApproveHistory" }
Invoke-Winprep -Python $Python -Arguments $arguments

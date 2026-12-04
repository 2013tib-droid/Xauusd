# Parameter reference: reports/PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Server, [string]$Terminal, [string]$Symbol, [string]$Run, [switch]$Resume)
. "$PSScriptRoot/common.ps1"
$arguments = @('probe', "--root=$Root")
$arguments += "--server=$Server"
if ($Terminal) { $arguments += "--terminal=$Terminal" }
if ($Symbol) { $arguments += "--symbol=$Symbol" }
if ($Run) { $arguments += "--run=$Run" }
if ($Resume) { $arguments += '--resume' }
Invoke-Winprep -Python $Python -Arguments $arguments

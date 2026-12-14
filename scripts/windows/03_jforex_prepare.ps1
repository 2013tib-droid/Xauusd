# Parameter reference: reports/PHASE_02B_HDR2_OWNER_RUNBOOK.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$JForex, [Parameter(Mandatory)][string]$ApiJar,
    [Parameter(Mandatory)][string]$Run, [ValidateSet('Probe','Pilot','Full')][string]$Stage = 'Pilot',
    [string]$Window, [string]$AuthorizeFull, [switch]$Resume, [string]$ApproveHistory, [string]$ClientBuild)
. "$PSScriptRoot/common.ps1"
$arguments = @('jforex', "--root=$Root")
$arguments += @("--jforex=$JForex", "--api-jar=$ApiJar", "--run=$Run", "--stage=$Stage")
if ($ClientBuild) { $arguments += "--client-build=$ClientBuild" }
if ($Window) { $arguments += "--window=$Window" }
if ($AuthorizeFull) { $arguments += "--authorize-full=$AuthorizeFull" }
if ($Resume) { $arguments += '--resume' }
if ($ApproveHistory) { $arguments += "--approve-history=$ApproveHistory" }
Invoke-Winprep -Python $Python -Arguments $arguments

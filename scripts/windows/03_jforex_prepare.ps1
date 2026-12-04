# Parameter reference: reports/PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$JForex, [Parameter(Mandatory)][string]$ApiJar,
    [Parameter(Mandatory)][string]$Run, [ValidateSet('Probe','Pilot','Full')][string]$Stage = 'Pilot',
    [string]$Window, [string]$AuthorizeFull, [switch]$Resume)
. "$PSScriptRoot/common.ps1"
$arguments = @('jforex', "--root=$Root")
$arguments += @("--jforex=$JForex", "--api-jar=$ApiJar", "--run=$Run", "--stage=$Stage")
if ($Window) { $arguments += "--window=$Window" }
if ($AuthorizeFull) { $arguments += "--authorize-full=$AuthorizeFull" }
if ($Resume) { $arguments += '--resume' }
Invoke-Winprep -Python $Python -Arguments $arguments

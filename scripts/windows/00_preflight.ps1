# Parameter reference: reports/PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [ValidateSet('XM','JForex')][string]$Provider = 'XM', [string]$Terminal, [string]$JForex, [string]$ApiJar, [switch]$CheckNetwork)
. "$PSScriptRoot/common.ps1"
$arguments = @('preflight', "--root=$Root")
$arguments += "--provider=$Provider"
if ($Terminal) { $arguments += "--terminal=$Terminal" }
if ($JForex) { $arguments += "--jforex=$JForex" }
if ($ApiJar) { $arguments += "--api-jar=$ApiJar" }
if ($CheckNetwork) { $arguments += '--check-network' }
Invoke-Winprep -Python $Python -Arguments $arguments

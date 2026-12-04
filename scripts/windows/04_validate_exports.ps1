# Parameter reference: reports/PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md
[CmdletBinding()]
param([string]$Python = 'python.exe', [Parameter(Mandatory)][string]$Root, [ValidateSet('mt5','jforex')][Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$InputFolder, [Parameter(Mandatory)][string]$Destination)
. "$PSScriptRoot/common.ps1"
$arguments = @('validate', "--root=$Root")
$arguments += @("--source=$Source", "--input=$InputFolder", "--destination=$Destination")
Invoke-Winprep -Python $Python -Arguments $arguments

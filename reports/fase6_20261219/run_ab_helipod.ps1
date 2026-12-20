# Jalankan dari K2 bersih. Skrip operator berada di checkout terpisah.
param(
  [Parameter(Mandatory)][string]$ReviewRef,
  [Parameter(Mandatory)][string]$EdrL8Ref,
  [Parameter(Mandatory)][string]$Node,
  [ValidateRange(0,2147483)][int]$DelaySeconds = 0
)
$ErrorActionPreference = 'Stop'
$sha = '44b41c81c2172cb1db05a3d9117e4f86cee7ca30'
Set-Location 'C:\QuantLab\wt\44b41c81c217'
& "$PSScriptRoot\..\..\tools\owner\l8_tanpa_agen.ps1" -Sha $sha -Venv 'C:\QuantLab\venv\44b41c81c217' -Node $Node -ReviewRef $ReviewRef -EdrL8Ref $EdrL8Ref -DelaySeconds $DelaySeconds -KontrolHelipod
exit $LASTEXITCODE

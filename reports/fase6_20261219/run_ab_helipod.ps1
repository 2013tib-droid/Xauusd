# Varian Helipod dari reports\owner_evidence_20261212\dciqa_ab\run_ab.ps1 (bukti 12 Des, tidak diubah).
# Kontrol: 10x DC-IQA-01 pada 060ab84 dari C:\QuantLab\wt\kontrol-060ab8428049 dengan
# C:\QuantLab\venv\kontrol-060ab8428049 (3.12.10), bukti di C:\QuantLab\evidence\dciqa-ab-<stamp>,
# berselang-seling dengan run kandidat K2 (tools\owner\kontrol_helipod.ps1).
# -DelaySeconds: jeda awal untuk memutus RDP sebelum pengukuran. Urutan: runbook L8 bagian 5.
# Jalankan dari checkout alat terpisah yang bersih; skrip ini pindah sendiri ke worktree K2.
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

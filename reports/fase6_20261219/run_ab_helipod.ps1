# Varian Helipod dari reports\owner_evidence_20261212\dciqa_ab\run_ab.ps1 (bukti 12 Des, tidak diubah).
# Kontrol: 10x DC-IQA-01 pada 060ab84 dari C:\QuantLab\wt\kontrol-060ab8428049 dengan
# C:\QuantLab\venv\kontrol-060ab8428049 (3.12.10), bukti di C:\QuantLab\evidence\dciqa-ab-<stamp>,
# berselang-seling dengan run kandidat a7fea9020f2f (tools\owner\kontrol_helipod.ps1).
# -DelaySeconds: jeda awal untuk memutus RDP sebelum pengukuran. Urutan: runbook L8 bagian 5.
# Jalankan dari checkout alat terpisah yang bersih; skrip ini pindah sendiri ke worktree kandidat.
# Kandidat dikunci: Jalur 1, keputusan owner 24 Des (#210), menggantikan K2 44b41c8.
param(
  [Parameter(Mandatory)][string]$ReviewRef,
  [Parameter(Mandatory)][string]$EdrL8Ref,
  [Parameter(Mandatory)][string]$Node,
  [ValidateRange(0,2147483)][int]$DelaySeconds = 0
)
$ErrorActionPreference = 'Stop'
$sha = 'a7fea9020f2fbc3006cd9aa672c1330276ea4216'
Set-Location 'C:\QuantLab\wt\a7fea9020f2f'
& "$PSScriptRoot\..\..\tools\owner\l8_tanpa_agen.ps1" -Sha $sha -Venv 'C:\QuantLab\venv\a7fea9020f2f' -Node $Node -ReviewRef $ReviewRef -EdrL8Ref $EdrL8Ref -DelaySeconds $DelaySeconds -KontrolHelipod
exit $LASTEXITCODE

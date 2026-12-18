<#
.SYNOPSIS
  Rollback pembatasan RDP: mengembalikan RemoteAddress aturan RDP bawaan ke nilai cadangan (atau Any).
  Firewall TETAP ON: skrip ini tidak menyentuh status profil dan tidak meng-import .wfw lama
  (cadangan .wfw 12:19/13:10/20:12 diambil saat firewall OFF dan akan mematikan firewall).
  Jalankan dari konsol VNC/OrcaTerm Tencent Lighthouse bila owner tidak bisa RDP.
.EXAMPLE
  .\Pulihkan-Rdp.ps1 -Cadangan C:\QuantLab\state\firewall\rdp-aturan-sebelum-<ts>.json
  .\Pulihkan-Rdp.ps1 -KeAny     # darurat: kembali ke keadaan 20:24 (RDP Any, firewall ON)
#>
[CmdletBinding()]
param([string]$Cadangan, [switch]$KeAny)
$ErrorActionPreference = 'Stop'
$aturan = 'RemoteDesktop-UserMode-In-TCP', 'RemoteDesktop-UserMode-In-UDP', 'RemoteDesktop-Shadow-In-TCP'
if ($Cadangan) {
  foreach ($r in (Get-Content $Cadangan -Raw | ConvertFrom-Json)) {
    Set-NetFirewallRule -Name $r.Name -RemoteAddress @($r.RemoteAddress)
  }
} elseif ($KeAny) {
  foreach ($n in $aturan) { Set-NetFirewallRule -Name $n -RemoteAddress Any }
} else { throw 'Pilih -Cadangan <json> atau -KeAny.' }
foreach ($n in $aturan) { Enable-NetFirewallRule -Name $n }
Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction | Format-Table -AutoSize
foreach ($n in $aturan) { "{0}: [{1}]" -f $n, ((Get-NetFirewallRule -Name $n | Get-NetFirewallAddressFilter).RemoteAddress -join ',') }

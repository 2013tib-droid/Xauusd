# VPS-SEC-01 ronde 3: aktifkan firewall Windows dengan rollback otomatis (dead-man) dan pemantau RDP.
# Dead-man mematikan firewall $Menit menit sesudah aktivasi, kecuali Pantau-RdpFirewall.ps1 melihat
# koneksi RDP BARU (event 1149 + 25/21) selama ketiga profil tetap Enabled, lalu membatalkannya.
param([int]$Menit = 30)
$ErrorActionPreference = 'Stop'
$st  = 'C:\QuantLab\state\firewall'
$ts  = Get-Date -Format 'yyyyMMdd-HHmmss'
$wfw = "$st\firewall-sebelum-$ts.wfw"
New-Item -ItemType Directory -Force $st | Out-Null

# 1. Cadangan + rollback
netsh advfirewall export $wfw | Out-Null
Get-NetFirewallProfile | Format-List Name,Enabled,DefaultInboundAction,DefaultOutboundAction,LogBlocked,LogFileName |
    Out-File "$st\profil-sebelum-$ts.txt"
@"
# Rollback firewall QuantLab: memulihkan kebijakan sebelum $ts (semua profil OFF).
netsh advfirewall import "$wfw"
netsh advfirewall set allprofiles state off
Get-NetFirewallProfile | Select Name,Enabled
"@ | Set-Content "$st\rollback.ps1"

# 2. Prasyarat: aturan RDP bawaan aktif
$rdp = Get-NetFirewallRule -Name 'RemoteDesktop-UserMode-In-TCP','RemoteDesktop-UserMode-In-UDP'
if ($rdp | Where-Object { $_.Enabled -ne 'True' -or $_.Action -ne 'Allow' }) { throw 'Aturan RDP bawaan tidak aktif; batal.' }

# 3. Dead-man dipasang SEBELUM aktivasi
$waktu = (Get-Date).AddMinutes($Menit)
$aksi  = New-ScheduledTaskAction -Execute 'netsh.exe' -Argument 'advfirewall set allprofiles state off'
$pem   = New-ScheduledTaskTrigger -Once -At $waktu
$pr    = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -RunLevel Highest
Register-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'FirewallDeadman' -Action $aksi -Trigger $pem -Principal $pr -Force | Out-Null

# 4. Aktivasi (sama dengan ronde 2)
Set-NetFirewallProfile -All -Enabled True -DefaultInboundAction Block -DefaultOutboundAction Allow -LogBlocked True -LogMaxSizeKilobytes 16384
$aktif = Get-Date
"aktivasi=$($aktif.ToString('o'))`ndeadman=$($waktu.ToString('o'))`ncadangan=$wfw" | Set-Content "$st\aktivasi-$ts.txt"
Get-NetFirewallProfile | Select Name,Enabled,DefaultInboundAction,DefaultOutboundAction,LogBlocked | Format-Table | Out-String
"AKTIF $($aktif.ToString('HH:mm:ss')); dead-man $($waktu.ToString('HH:mm:ss')); stempel $ts"

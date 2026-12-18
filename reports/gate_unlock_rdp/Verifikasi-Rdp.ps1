<#
.SYNOPSIS
  Verifikasi read-only pembatasan RDP; keluaran tersanitasi (tanpa IP/SID/nama akun penyerang).
  -IzinkanAlamat: daftar izin owner, dipakai hanya untuk mencocokkan; tidak dicetak.
#>
[CmdletBinding()]
param([string[]]$IzinkanAlamat = @(), [int]$Menit = 60)
$ErrorActionPreference = 'Stop'
$aturan = 'RemoteDesktop-UserMode-In-TCP', 'RemoteDesktop-UserMode-In-UDP', 'RemoteDesktop-Shadow-In-TCP'
$mulai  = (Get-Date).AddMinutes(-$Menit)
function Get-Data($e) { $d = @{}; ([xml]$e.ToXml()).Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }; $d }
function Test-Izin($ip) {
  foreach ($c in $IzinkanAlamat) {
    $net, $len = $c.Split('/'); try { $a = [Net.IPAddress]::Parse($ip).GetAddressBytes() } catch { return $false }
    $b = [Net.IPAddress]::Parse($net).GetAddressBytes(); if ($a.Length -ne $b.Length) { continue }
    $bits = if ($len) { [int]$len } else { $a.Length * 8 }; $ok = $true
    for ($i = 0; $i -lt $a.Length; $i++) { $m = [Math]::Max(0, [Math]::Min(8, $bits - 8 * $i)); $k = [byte](0xFF -shl (8 - $m) -band 0xFF); if (($a[$i] -band $k) -ne ($b[$i] -band $k)) { $ok = $false; break } }
    if ($ok) { return $true }
  }
  $false
}

"Waktu host: $(Get-Date -Format o)  jendela: $Menit menit"
'## Profil'; Get-NetFirewallProfile | ForEach-Object { "  {0}: Enabled={1} Inbound={2} LogBlocked={3}" -f $_.Name, $_.Enabled, $_.DefaultInboundAction, $_.LogBlocked }
'## Aturan RDP'
foreach ($n in $aturan) { $r = Get-NetFirewallRule -Name $n; $ra = @(($r | Get-NetFirewallAddressFilter).RemoteAddress); "  {0}: Enabled={1} Remote={2}" -f $n, $r.Enabled, $(if ($ra -contains 'Any') { 'ANY' } else { "$($ra.Count) alamat terbatas" }) }

'## Aturan allow inbound lain yang efektif di Public dan bisa mencakup TCP 3389 dari Any'
$lain = Get-NetFirewallRule -Direction Inbound -Enabled True -Action Allow | Where-Object { $_.Name -notin $aturan -and ($_.Profile -eq 'Any' -or $_.Profile -match 'Public') } | Where-Object {
  $pf = $_ | Get-NetFirewallPortFilter; $af = $_ | Get-NetFirewallAddressFilter; $ap = $_ | Get-NetFirewallApplicationFilter
  ($pf.Protocol -in 'TCP', 'Any') -and ($pf.LocalPort -contains 'Any' -or $pf.LocalPort -contains '3389') -and ($af.RemoteAddress -contains 'Any') -and ($ap.Program -eq 'Any') -and (-not $ap.Package)
}
"  jumlah: $(@($lain).Count)"; $lain | ForEach-Object { "  - $($_.Name)" }

'## 4625 (logon gagal) per 10 menit'
$f = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = 4625; StartTime = $mulai } -ErrorAction SilentlyContinue)
$f | Group-Object { $_.TimeCreated.ToString('HH:') + ([Math]::Floor($_.TimeCreated.Minute / 10) * 10).ToString('00') } | Sort-Object Name | ForEach-Object { "  {0}  {1}" -f $_.Name, $_.Count }
$fd = $f | ForEach-Object { Get-Data $_ }
"  total={0} sumber_berbeda={1} dari_sumber_izin={2}" -f $f.Count, @($fd.IpAddress | Sort-Object -Unique).Count, @($fd | Where-Object { Test-Izin $_.IpAddress }).Count
$fd | Group-Object { "LT$($_.LogonType)/$($_.AuthenticationPackageName)/$($_.SubStatus)" } | ForEach-Object { "  {0}: {1}" -f $_.Name, $_.Count }

'## 4624 jarak jauh (tipe 3/10) dan RCM 1149 dalam jendela'
$s = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = 4624; StartTime = $mulai } -ErrorAction SilentlyContinue | ForEach-Object { Get-Data $_ } | Where-Object { $_.LogonType -in '3', '10' -and $_.IpAddress -notin '-', '', '127.0.0.1', '::1' })
"  4624 remote={0} dari_sumber_izin={1} LAINNYA={2}" -f $s.Count, @($s | Where-Object { Test-Izin $_.IpAddress }).Count, @($s | Where-Object { -not (Test-Izin $_.IpAddress) }).Count
$r1149 = @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational'; Id = 1149; StartTime = $mulai } -ErrorAction SilentlyContinue | ForEach-Object { ([xml]$_.ToXml()).Event.UserData.EventXML.Param3 })
"  1149={0} dari_sumber_izin={1} LAINNYA={2}" -f $r1149.Count, @($r1149 | Where-Object { Test-Izin $_ }).Count, @($r1149 | Where-Object { -not (Test-Izin $_) }).Count
if (@($s | Where-Object { -not (Test-Izin $_.IpAddress) }).Count -or @($r1149 | Where-Object { -not (Test-Izin $_) }).Count) { '  PERINGATAN: ada logon sukses dari sumber di luar daftar izin -> BERHENTI, eskalasi ke owner.' }

'## pfirewall.log: DROP ke port 3389 dalam jendela'
$log = "$env:SystemRoot\system32\LogFiles\Firewall\pfirewall.log"
$drop = @(Get-Content $log -ErrorAction SilentlyContinue | Where-Object { $_ -match '^\d{4}-' } | ForEach-Object {
  $c = $_ -split ' '; if ($c[2] -eq 'DROP' -and $c[7] -eq '3389' -and [datetime]"$($c[0]) $($c[1])" -ge $mulai) { $c[3] } })
$drop | Group-Object | ForEach-Object { "  {0} 3389: {1}" -f $_.Name, $_.Count }
"  total={0}" -f $drop.Count
'## Retensi log'
foreach ($ln in 'Security', 'Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational') {
  $l = Get-WinEvent -ListLog $ln; $o = (Get-WinEvent -LogName $ln -MaxEvents 1 -Oldest).TimeCreated
  "  {0}: max={1} MB mode={2} tertua={3:HH:mm}" -f ($ln -replace '.*/', 'RCM/'), [Math]::Round($l.MaximumSizeInBytes / 1MB, 1), $l.LogMode, $o
}
'Catatan: tidak adanya event bukan bukti tidak ada intrusi.'

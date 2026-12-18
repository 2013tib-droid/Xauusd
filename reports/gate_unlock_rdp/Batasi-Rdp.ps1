<#
.SYNOPSIS
  Gate Unlock Paket B: membatasi aturan RDP bawaan Windows ke alamat sumber yang DISETUJUI OWNER.
.DESCRIPTION
  - Default = simulasi (tidak mengubah apa pun). Perubahan hanya dengan -Terapkan, dijalankan owner secara interaktif.
  - Firewall tetap ON; skrip menolak jalan bila ada profil yang tidak True/Block.
  - Tidak membuat tugas terjadwal / dead-man. Jalur pemulihan = konsol VNC/OrcaTerm Tencent Lighthouse + Pulihkan-Rdp.ps1.
  - Menolak Any, 0.0.0.0/0 dan prefix luas (IPv4 < /29, IPv6 < /64).
  - Bila dijalankan dari sesi RDP, menolak bila sumber sesi saat ini tidak termasuk daftar izin (mencegah mengunci diri).
.EXAMPLE
  .\Batasi-Rdp.ps1 -IzinkanAlamat 203.0.113.7            # simulasi
  .\Batasi-Rdp.ps1 -IzinkanAlamat 203.0.113.7 -Terapkan  # perubahan (hanya owner, dengan konsol pemulihan terbuka)
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string[]]$IzinkanAlamat,
  [switch]$Terapkan
)
$ErrorActionPreference = 'Stop'
$aturan = 'RemoteDesktop-UserMode-In-TCP', 'RemoteDesktop-UserMode-In-UDP', 'RemoteDesktop-Shadow-In-TCP'
$state  = 'C:\QuantLab\state\firewall'
$ts     = Get-Date -Format 'yyyyMMdd-HHmmss'

function Test-DalamCidr([string]$Ip, [string]$Cidr) {
  $net, $len = $Cidr.Split('/')
  $a = [System.Net.IPAddress]::Parse($Ip).GetAddressBytes()
  $b = [System.Net.IPAddress]::Parse($net).GetAddressBytes()
  if ($a.Length -ne $b.Length) { return $false }
  $bits = if ($len) { [int]$len } else { $a.Length * 8 }
  for ($i = 0; $i -lt $a.Length; $i++) {
    $m = [Math]::Max(0, [Math]::Min(8, $bits - 8 * $i))
    $mask = [byte](0xFF -shl (8 - $m) -band 0xFF)
    if (($a[$i] -band $mask) -ne ($b[$i] -band $mask)) { return $false }
  }
  return $true
}

# 1. Validasi daftar izin
foreach ($c in $IzinkanAlamat) {
  $ip, $len = $c.Split('/')
  $addr = [System.Net.IPAddress]::Parse($ip)
  if ($addr.Equals([System.Net.IPAddress]::Any) -or $addr.Equals([System.Net.IPAddress]::IPv6Any)) { throw "Alamat Any ditolak: $c" }
  if ($addr.AddressFamily -eq 'InterNetwork') { $min = 29; $max = 32 } else { $min = 64; $max = 128 }
  if ($len -and ([int]$len -lt $min -or [int]$len -gt $max)) { throw "Prefix $c terlalu luas atau tidak sah (minimal /$min)." }
}

# 2. Firewall harus aktif di semua profil
$bad = Get-NetFirewallProfile | Where-Object { -not $_.Enabled -or $_.DefaultInboundAction -ne 'Block' }
if ($bad) { throw "Profil tidak True/Block: $($bad.Name -join ','). Berhenti; jangan lanjut tanpa firewall aktif." }

# 3. Cegah mengunci diri: sumber sesi RDP aktif harus termasuk daftar izin
$sesi = @(Get-NetTCPConnection -LocalPort 3389 -State Established -ErrorAction SilentlyContinue |
          Select-Object -ExpandProperty RemoteAddress -Unique)
# Catatan: koneksi brute-force juga berstatus Established selama NLA, jadi tidak semua sumber harus cocok.
function Test-Izin([string]$Ip) { [bool]($IzinkanAlamat | Where-Object { Test-DalamCidr $Ip $_ }) }
if ($sesi.Count -eq 0) {
  Write-Warning 'Tidak ada sesi RDP TCP aktif (mungkin dijalankan dari konsol VNC). Pastikan alamat Anda benar.'
} else {
  if (-not ($sesi | Where-Object { Test-Izin $_ })) { throw 'Tidak ada koneksi RDP aktif dari daftar izin. Berhenti agar owner tidak terkunci.' }
  $terakhir = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-TerminalServices-RemoteConnectionManager/Operational'; Id = 1149 } -MaxEvents 1 -ErrorAction SilentlyContinue
  if ($terakhir) {
    $src = ([xml]$terakhir.ToXml()).Event.UserData.EventXML.Param3
    if (-not (Test-Izin $src)) { throw 'Sumber autentikasi RDP terakhir (1149) tidak termasuk daftar izin. Berhenti agar owner tidak terkunci.' }
  }
  "Pengaman lock-out: sesi owner cocok dengan daftar izin; $(@($sesi | Where-Object { -not (Test-Izin $_) }).Count) koneksi lain akan tertolak."
}

# 4. Rencana
$sebelum = foreach ($n in $aturan) {
  $r = Get-NetFirewallRule -Name $n
  [pscustomobject]@{ Name = $n; Enabled = [string]$r.Enabled; RemoteAddress = @(($r | Get-NetFirewallAddressFilter).RemoteAddress) }
}
"Rencana: RemoteAddress aturan berikut -> $($IzinkanAlamat.Count) alamat yang disetujui owner"
$sebelum | ForEach-Object { "  $($_.Name): sekarang [$($_.RemoteAddress -join ',')]" }

if (-not $Terapkan) { 'SIMULASI: tidak ada perubahan. Tambahkan -Terapkan hanya setelah persetujuan owner.'; return }

# 5. Cadangan (firewall aktif) lalu terapkan
$sebelum | ConvertTo-Json | Set-Content -Encoding utf8 "$state\rdp-aturan-sebelum-$ts.json"
netsh advfirewall export "$state\firewall-aktif-sebelum-batasi-$ts.wfw" | Out-Null
foreach ($n in $aturan) { Set-NetFirewallRule -Name $n -RemoteAddress $IzinkanAlamat }

# 6. Verifikasi langsung
Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction | Format-Table -AutoSize
foreach ($n in $aturan) { "{0}: {1} alamat" -f $n, @((Get-NetFirewallRule -Name $n | Get-NetFirewallAddressFilter).RemoteAddress).Count }
"Cadangan: $state\rdp-aturan-sebelum-$ts.json. Rollback (firewall tetap ON): .\Pulihkan-Rdp.ps1 -Cadangan <file json>"
'Langkah berikut: putus dan sambung ulang dari jalur yang diizinkan dalam 1-5 menit; uji jalur nonizin (mis. HP data seluler) harus GAGAL.'

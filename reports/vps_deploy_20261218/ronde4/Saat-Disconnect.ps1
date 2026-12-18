# Ronde 4 (VPS-SEC-01 + VPS-L8-01). Dijalankan tugas SYSTEM \QuantLab\SaatDisconnect, dipicu event 24
# (LocalSessionManager: sesi RDP terputus). Tidak ada gate atau ambang yang diubah.
#  1. Firewall: Aktifkan-Firewall.ps1 (cadangan + rollback + dead-man 30 menit SEBELUM aktivasi), lalu
#     Pantau-RdpFirewall.ps1 menunggu koneksi RDP BARU. LULUS -> tugas ini menghapus dirinya sendiri.
#     TIDAK TERVERIFIKASI -> dead-man mematikan firewall; tugas tetap terdaftar untuk disconnect berikutnya.
#  2. Probe CPU 300 dtk prioritas High, SEKALI (penanda probe-selesai.txt). Proses yang masih ada dicatat:
#     kelas 'bersih' hanya bila tidak ada IDE/agen/peramban/MT5/python/node; selain itu 'idle-terputus'.
$ErrorActionPreference = 'Continue'
$st  = 'C:\QuantLab\state\firewall'
$log = "$st\saat-disconnect.log"
function Tulis($m) { "$(Get-Date -f o) $m" | Add-Content $log }

$p = Get-NetFirewallProfile
if (-not ($p | Where-Object { -not $_.Enabled })) { Tulis 'lewati: firewall sudah aktif (percobaan lain berjalan)'; exit 0 }
Start-Sleep -Seconds 20   # biarkan disconnect selesai

# Probe CPU dimulai di latar (sekali saja)
$tanda = 'C:\QuantLab\evidence\probe-selesai.txt'
$probeJob = $null
if (-not (Test-Path $tanda)) {
    $probeJob = Start-Job {
        $ts = Get-Date -Format 'yyyyMMdd-HHmmss'
        $ev = "C:\QuantLab\evidence\probe-disconnect-$ts"
        New-Item -ItemType Directory -Force $ev | Out-Null
        $sisa = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(Code|claude|msedge|chrome|firefox|terminal64|python|node)$' }
        $kelas = if ($sisa) { 'idle-terputus' } else { 'bersih' }
        @("kelas=$kelas", "mulai=$((Get-Date).ToString('o'))") + ($sisa | Group-Object ProcessName | ForEach-Object { "proses $($_.Name) x$($_.Count)" }) |
            Set-Content "$ev\kelas.txt"
        Start-Sleep -Seconds 30
        $c = '\Processor(_Total)\% Processor Time', '\Processor(_Total)\% DPC Time', '\Processor(_Total)\% Interrupt Time', '\System\Processor Queue Length'
        $cj = Start-Job -ArgumentList $ev, $c {
            param($ev, $c)
            'waktu,cpu,dpc,interrupt,antrean' | Set-Content "$ev\counter.csv"
            Get-Counter $c -SampleInterval 2 -MaxSamples 155 | ForEach-Object {
                $v = $_.CounterSamples | ForEach-Object { [string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0:F2}', $_.CookedValue) }
                "$($_.Timestamp.ToString('HH:mm:ss')),$($v -join ',')" | Add-Content "$ev\counter.csv"
            }
        }
        Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 ProcessName, Id, CPU |
            Format-Table -AutoSize | Out-File "$ev\proses-awal.txt"
        & 'C:\QuantLab\diag\venv-29c9f44cb7e5\Scripts\python.exe' -I 'C:\QuantLab\tools\probe_jeda_cpu.py' --detik 300 --prioritas-tinggi --json "$ev\probe.json" *> "$ev\ringkas.txt"
        Receive-Job $cj -Wait | Out-Null
        Get-ChildItem $ev -File | Get-FileHash -Algorithm SHA256 | ForEach-Object { "{0}  {1}" -f $_.Hash.ToLower(), (Split-Path $_.Path -Leaf) } | Set-Content "$ev\SHA256SUMS.txt"
        "$ev kelas=$kelas" | Set-Content 'C:\QuantLab\evidence\probe-selesai.txt'
    }
    Tulis 'probe CPU dimulai'
}

# Firewall + pemantau
$out = & 'C:\QuantLab\tools\Aktifkan-Firewall.ps1' -Menit 30 2>&1 | Out-String
Tulis "aktivasi: $($out.Trim() -replace '\s+', ' ')"
$aktif = Get-Date
$stempel = Get-Date -Format 'yyyyMMdd-HHmmss'
& 'C:\QuantLab\tools\Pantau-RdpFirewall.ps1' -Aktivasi $aktif -Stempel $stempel -BatasMenit 29 | Out-Null
$hasil = $LASTEXITCODE
Tulis "pemantau exit=$hasil (0=LULUS, 1=tidak terverifikasi, 2=profil mati)"
if ($probeJob) { Receive-Job $probeJob -Wait | Out-Null; Tulis 'probe CPU selesai' }
if ($hasil -eq 0) {
    Unregister-ScheduledTask -TaskPath '\QuantLab\' -TaskName 'SaatDisconnect' -Confirm:$false
    Tulis 'RDP lewat firewall TERVERIFIKASI; tugas SaatDisconnect dihapus, firewall tetap aktif'
}

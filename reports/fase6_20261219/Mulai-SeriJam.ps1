# Mulai / lanjutkan seri jam B22 (append, aman diulang). Jalankan lagi SESUDAH reboot, setelah login RDP.
# Jangan resync manual (w32tm /resync) sesudah boot: V1 menuntut sinkron otomatis (CLK-BOOT-01).
# Proses dibuat lewat WMI (Win32_Process.Create) agar tidak ikut mati saat VS Code/terminal ditutup.
# Bukan tugas terjadwal dan bukan SYSTEM: berjalan sebagai user yang menjalankan skrip ini.
param([double]$Hours = 30)
$wt  = 'C:\QuantLab\wt-fase6\deployment\vps\scripts\Measure-QuantLabClock.ps1'
$cfg = 'C:\QuantLab\config\vps.config.b22.psd1'
$ev  = 'C:\QuantLab\evidence\b22-20261219'
$jalan = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'Measure-QuantLabClock|Cek-SilangJam' }
if ($jalan) { "SUDAH JALAN: PID " + (($jalan | ForEach-Object ProcessId) -join ', ') + " (tidak dimulai ganda)"; exit 0 }
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$c1 = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$wt`" -ConfigPath `"$cfg`" -Hours $Hours -IntervalSeconds 300"
$c2 = "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"C:\QuantLab\tools\Cek-SilangJam.ps1`" -Hours $Hours"
$a = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{ CommandLine = $c1; CurrentDirectory = $ev }
$b = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{ CommandLine = $c2; CurrentDirectory = $ev }
"{0} mulai seri PID {1} (rc {2}), cek-silang PID {3} (rc {4}), boot {5}" -f [DateTime]::UtcNow.ToString('o'), $a.ProcessId, $a.ReturnValue, $b.ProcessId, $b.ReturnValue, (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o') | Tee-Object -Append "$ev\jalan.log"
# B22c — seri jam Helipod selama 24 jam

**Persiapan saja. Deployment HOLD.** Owner menyetujui seri pengganti. B22b
tetap berjalan sampai penilaian formal pada salinan lengkap. Batas pertama
adalah 21 Desember 2026 09:37:25.6140964Z, mengikuti pecahan detik baris
pertama. Tunggu baris yang mencapai batas itu. Ikuti [#173](PERSIAPAN_PENILAIAN_B22.md)
dengan jalur dan waktu seri yang benar. Simpan hasil formal, verifikasi reboot,
pernyataan owner dan hash. Jangan mengubah bukti, tugas atau proses B22b selama seri.

## 1. Prasyarat setelah penutupan formal B22b

- Pastikan hasil regresi dan review disetujui, PR sudah merged, serta owner
  mengizinkan pemasangan dan jendela reboot. Tanpa itu berhenti di sini.
- Pastikan proses lama sudah ditutup dan tugas startup serta reboot B22b
  sudah nonaktif dalam prosedur penutupan yang diotorisasi. Periksa kembali
  jadwal Windows Update, ruang disk, akses pemulihan dan beban VPS.
- Buat worktree alat bersih di C:\QuantLab\wt-b22c dengan git worktree add
  --detach pada SHA merge yang disetujui. Catat git rev-parse HEAD dan
  git status --porcelain. Jangan mengganti K2, venv atau konfigurasi produksi.
- Buat salinan baru konfigurasi B22b yang sudah diverifikasi sebagai
  C:\QuantLab\config\vps.config.b22c.psd1. Ubah hanya Paths.Evidence menjadi
  C:\QuantLab\evidence\b22c. Pastikan direktori baru kosong dan lokal,
  tanpa tautan. Bandingkan peer, TargetOffsetS dan seluruh nilai lain.
- Gunakan Windows PowerShell 5.1 Administrator. Pastikan akun startup S4U
  dapat membaca event System, menulis ke direktori baru dan menjalankan WMI.
  Periksa event terakhir terhadap boot aktual. Jika tidak cocok, hentikan.
  Periksa keluaran w32tm berbahasa Inggris (Source dan Leap Indicator).
  Dilarang melakukan resync manual atau mengubah layanan jam.

~~~powershell
$ErrorActionPreference = 'Stop'
$wt = 'C:\QuantLab\wt-b22c'
$ev = 'C:\QuantLab\evidence\b22c'
$cfg = 'C:\QuantLab\config\vps.config.b22c.psd1'
$launcher = Join-Path $wt 'reports\fase6_20261219\Lanjut-SeriJam-B22c.ps1'
$csv = Join-Path $ev "clock-series-$env:COMPUTERNAME.csv"
if ($env:QUANTLAB_VPS_FACTS) { throw 'SIMULATION' }
Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Kernel-General';Id=12} -MaxEvents 1
w32tm /query /status
Get-FileHash $cfg,$launcher
& $launcher -Mode Baru
Get-Content (Join-Path $ev 'jalan.log')
~~~

Periksa kedua PID dan kedua CSV. Simpan timestamp UTC lengkap sampel pertama,
boot, sumber, synced=True serta offset. Interval nominal 300 detik. Durasi
proses 30 jam memberi cadangan. Jangan melanjutkan jika peluncuran parsial.

## 2. Jadwalkan satu reboot

Dengan akun operator yang disetujui, daftarkan tugas QuantLab-B22c-Lanjut
(AtStartup, S4U, RunLevel Highest, tanpa delay, IgnoreNew, tanpa retry)
dengan executable Windows PowerShell 5.1 dan argumen berikut.

~~~text
-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "C:\QuantLab\wt-b22c\reports\fase6_20261219\Lanjut-SeriJam-B22c.ps1" -Mode Lanjut
~~~

Uji tugas saat kedua proses aktif. Harus ada SUDAH_JALAN di jalan.log
tanpa PID baru. Verifikasi task masih aktif. Jadwalkan QuantLab-B22c-Reboot
sekali, 1–3 jam setelah awal, di luar jendela update. Gunakan waktu lokal
Task Scheduler yang setara dengan UTC yang dicatat. Jangan aktifkan
StartWhenAvailable atau retry. Gunakan powershell.exe -NoProfile -NonInteractive
dengan -File menunjuk skrip lokal baru berisi blok berikut di luar worktree.
Periksa isi, kebijakan eksekusi skrip akun tugas dan persetujuan reboot sebelum mengaktifkan tugas.

~~~powershell
$ErrorActionPreference = 'Stop'
$csv = "C:\QuantLab\evidence\b22c\clock-series-$env:COMPUTERNAME.csv"
$old = (Import-Csv $csv | Select-Object -Last 1).utc
$sw = [Diagnostics.Stopwatch]::StartNew()
do {
    Start-Sleep -Seconds 2
    $row = Import-Csv $csv | Select-Object -Last 1
    if ($sw.Elapsed.TotalSeconds -gt 360) { throw 'NO_FRESH_SAMPLE' }
} until ($row.utc -ne $old)
$age = ([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($row.utc)).TotalSeconds
if ($age -lt 0 -or $age -gt 10 -or $row.synced -ne 'True') { throw 'REBOOT_ABORT' }
[IO.File]::AppendAllText("$csv.reboot.log", [DateTime]::UtcNow.ToString('o') + " last=$($row.utc)" + [Environment]::NewLine)
shutdown.exe /r /t 0 /c "B22c reboot terjadwal"
if ($LASTEXITCODE -ne 0) { throw 'REBOOT_FAILED' }
~~~

## 3. Verifikasi restart dan tutup seri

- Hitung tenggat dari sampel terakhir sebelum reboot ditambah 600 detik.
  Periksa jalan.log, dua PID aktif, kedua CSV bertambah dan
  clock-series-HOST.csv.lanjut.log berisi START, CHECK, RECHECK dan APPEND
  untuk boot ini. Exit 0 tugas WMI hanya membuktikan pembuatan proses.
  Cek silang memakai waktu CIM sebagai diagnostik, tidak ikut V1b.
- Cocokkan boot_utc utama dengan event 12 baru sesudah sampel sebelumnya
  dan paling lambat saat sampel pertama pascaboot. Pastikan nilainya tetap
  pada sampel berikutnya. Catat event koreksi jam, jeda, semua percobaan,
  errors.log bila ada dan status sinkron. Jangan memotong baris atau
  mengulang seri untuk mengejar PASS. Bila FAIL, timeout, PID hilang,
  proses parsial atau tidak ada APPEND tepat waktu, amankan log dan laporkan
  ke IQA. Jangan menjalankan tugas ulang atau menggabungkan CSV.
- Setelah baris terakhir mencapai UTC pertama + 24 jam, salin seri, cek
  silang dan log ke direktori bukti baru, simpan SHA256. Jalankan blok
  salinan [#173](PERSIAPAN_PENILAIAN_B22.md) dengan $ev dan $cfg di atas,
  $test dari wt-b22c dan pembanding awal persis baris pertama B22c.
  Verifikasi rentang pada salinan. Blok penilaian resmi juga dapat menjalankan
  preflight V2 sehingga memerlukan izin cakupan owner. Arsipkan baris V1b,
  ringkasan, manifes, hash dan pernyataan tanpa resync. Semua syarat #173
  tetap berlaku termasuk setiap jeda dalam (0,600] detik dan offset absolut
  lebih kecil dari min(0.1, TargetOffsetS).
- Setelah disposisi dan izin penutupan, nonaktifkan kedua tugas B22c,
  hentikan hanya PID B22c yang terverifikasi bila masih aktif dan arsipkan
  berkas akhir. L8 HOLD sampai PASS formal dan seluruh gate terpenuhi.
  Pilot, historical backtest dan trading tetap NO-GO.

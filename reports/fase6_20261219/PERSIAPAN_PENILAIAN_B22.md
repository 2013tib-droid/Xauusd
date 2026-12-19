# Persiapan penilaian B22 di Helipod

**Menunggu bukti lengkap.** Semua waktu dalam UTC. Dokumen ini tidak menetapkan hasil B22 atau membuka L8.

## Kapan boleh dinilai

Tunggu sampai CSV utama memuat sampel dengan `utc` **pada atau sesudah 2026-12-20T03:24:01.2526156Z**. Pukul 03:24 dalam [laporan v2.07 §3](LAPORAN_APPLY_REBOOT_MT5_20261219.md) adalah perkiraan menit. Jika belum ada baris yang mencapai batas, tunggu sampel berikutnya (interval nominal 300 detik).

[Validator PowerShell, V1b](../../deployment/vps/scripts/Test-QuantLabVpsAcceptance.ps1#L50-L106) membaca seluruh salinan CSV sesuai urutan berkas. Ia menyimpan `$first` sekali, memperbarui `$prev` setiap baris dan menghitung `$span = ($prev - $first).TotalHours`. Syaratnya minimal 24 jam dan minimal satu perubahan boot yang sah. Waktu jeda tetap terhitung.

- Proses pertama mulai 19 Desember 03:23:58. Baris pertama [seri 09:35](bukti/b22-clock-series-0935.csv) bertanggal `2026-12-19T03:24:01.2526156Z`. Tambahkan 24 jam pada baris itu.
- Setelah boot 08:10:17, owner melanjutkan proses pukul 08:15:35. [Peluncur](Mulai-SeriJam.ps1) memakai lokasi yang sama dan [pengukur](../../deployment/vps/scripts/Measure-QuantLabClock.ps1) menambahkan baris dengan `AppendAllText`. Jeda yang dilaporkan antara 08:08:41,9 dan 08:15:37,7 adalah 415,8 detik. `-Hours 26` mengatur lama proses lanjutan sampai sekitar 20 Desember 10:15, tanpa mengatur ulang awal rentang.
- Jika bagian sebelum reboot hilang, hentikan prosedur dan laporkan ke IQA. Bahkan pada 20 Desember 08:15:37,7098056, berkas yang hanya dimulai dari sampel pertama setelah boot tersebut masih perlu memuat perubahan boot. Jangan menggabungkan potongan atau membuang baris.

## Perintah owner di VPS

Gunakan Windows PowerShell dalam sesi yang sama untuk kedua blok. Setelah batas waktu di atas, salin kedua berkas ke subfolder bukti baru. Biarkan proses berjalan. Blok pertama memeriksa batas waktu pada salinan dan menyimpan hash. Jika terjadi galat, berhenti sebelum blok kedua.

```powershell
$ErrorActionPreference = 'Stop'
$ev = 'C:\QuantLab\evidence\b22-20261219'
$cfg = 'C:\QuantLab\config\vps.config.b22.psd1'
$test = 'C:\QuantLab\wt-fase6\deployment\vps\scripts\Test-QuantLabVpsAcceptance.ps1'
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$dst = Join-Path $ev "bukti-$stamp"
New-Item -ItemType Directory -Path $dst | Out-Null
$seri = Join-Path $dst 'b22-clock-series.csv'
$silang = Join-Path $dst 'b22-clock-crosscheck.csv'
Copy-Item -LiteralPath (Join-Path $ev "clock-series-$env:COMPUTERNAME.csv") -Destination $seri
Copy-Item -LiteralPath (Join-Path $ev 'clock-crosscheck.csv') -Destination $silang
Get-FileHash -Algorithm SHA256 -LiteralPath $seri,$silang |
    Export-Csv -NoTypeInformation -Path (Join-Path $dst 'hash.csv')
$rows = @(Import-Csv -LiteralPath $seri)
if ($rows.Count -lt 2 -or $rows[0].utc -ne '2026-12-19T03:24:01.2526156Z') {
    throw 'Periksa asal dan kelengkapan seri bersama IQA'
}
if ([DateTimeOffset]::Parse($rows[-1].utc) -lt ([DateTimeOffset]::Parse($rows[0].utc)).AddHours(24)) {
    throw 'Belum 24 jam. Tunggu sampel berikutnya lalu buat salinan baru'
}
```

**Cakupan perintah penilaian.** Skrip resmi tidak memiliki opsi khusus V1b. Ia juga menjalankan dry-run deploy, cek jam saat ini dan, jika kandidat aktif serta dry-run sukses, preflight V2. Jalankan blok berikut hanya bila cakupan itu diizinkan owner sesuai mandat yang berlaku. Jika preflight belum diizinkan, simpan salinan dan tunda blok ini.

```powershell
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $test -ConfigPath $cfg -ClockCsv $seri
$kode = $LASTEXITCODE
"Exit seluruh pemeriksaan = $kode"
```

Baca baris **V1b** di konsol dan `ringkasan.txt` dalam `$ev\vps-acceptance-<UTC>` dari eksekusi itu. Kode keluar mencakup semua pemeriksaan otomatis. Jika baris tidak ada, hasil belum tersedia. Arsipkan folder tersebut bersama manifes `vps-acceptance-<UTC>.SHA256SUMS` dan folder `$dst`. Cocokkan hash `clock-series.csv` di paket dengan hash seri di `hash.csv`. Cek silang disimpan terpisah sebagai bukti pendukung untuk IQA. Jangan mengubah paket sesudah manifes dibuat. [Penilai L8](../../tools/owner/nilai_bukti_l8.py) memeriksa paket dan status V1b di ringkasan, tanpa menghitung ulang rentang CSV.

## AUTO-PASS dan disposisi IQA

Semua syarat berikut berlaku bersamaan pada seri utama.

- Minimal dua sampel dengan rentang ≥ 24 jam. `utc` dan `boot_utc` harus UTC eksplisit (Z atau +00:00), waktu sampel tidak di masa depan dan boot tidak melewati sampel.
- Urutan waktu naik ketat dengan setiap jeda > 0 dan ≤ 600 detik, termasuk saat reboot. Minimal satu perubahan `boot_utc` dengan waktu boot baru sesudah sampel sebelumnya dan paling lambat saat sampel sekarang.
- Setiap `synced=True` dan sumber ada di `Time.NtpServers` setelah penanda peer dipisahkan.
- Setiap `offset_s` terukur, numerik dan berhingga. Nilai absolut harus **lebih kecil** dari `min(0.1, Time.TargetOffsetS)`. [Konfigurasi B22](bukti/vps.config.b22.psd1) menetapkan 0,1 detik. Tepat ±100 ms sudah gagal.

Jeda > 600 detik, satu sampel tidak sinkron, sumber tidak sah, offset kosong atau |offset| ≥ 0,1 detik maupun pelanggaran lain menghasilkan AUTO-FAIL pada validasi. Simpan berkas asli, waktu dan baris terkait serta alasan validator untuk disposisi IQA. Jangan mengulang sampai hijau. IQA menentukan tindak lanjut termasuk kebutuhan seri baru.

**Root dispersion 8,01 detik** adalah informasi ketidakpastian W32Time. Catat bersama kondisi awal setelah boot yang dilaporkan (`synced=True`, offset −0,028848 detik, sekitar −28,8 ms) dan cek silang. V1b menguji `offset_s`. Dispersion tidak masuk perhitungan ambang. Simpan juga timeout cek silang untuk tinjauan, tanpa mengganti pengukuran utama.

## Risiko sebelum 24 jam

- **Sign out Administrator** dapat menghentikan kedua proses WMI milik pengguna. Gunakan Disconnect RDP dan pertahankan sesi sesuai [runbook §C](OWNER_RUNBOOK_20261219.md).
- **Reboot Windows Update** dapat memutus pencatatan. Koordinasikan jadwal dengan owner. Jika terjadi, catat waktu, ikuti prosedur lanjutan owner dan periksa jeda aktual. Reboot tambahan sendiri tidak otomatis menggagalkan V1b.
- **Resync manual** seperti `w32tm /resync` merusak bukti sinkronisasi otomatis. Hindari intervensi, dokumentasikan bila terjadi dan serahkan ke IQA meski skrip mencetak AUTO-PASS.

Minta pernyataan owner tentang tidak adanya resync manual selama seluruh rentang. CSV tidak membuktikannya. Penutupan B22 tetap memerlukan tinjauan independen.

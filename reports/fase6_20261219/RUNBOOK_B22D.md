# B22d — verifikasi pemulihan jam setelah reboot

**Draft / HOLD.** Tidak ada izin memulai seri, menghentikan B22c, mengubah
VPS atau menjalankan Nilai. Feature freeze berlaku. S15, V0a, L8, pilot,
historical backtest dan trading tetap HOLD/NO-GO.

## Metode dan alat operasi (23 Desember 2026)

Metode sudah diputuskan: [USULAN_METODE_B22D revisi 2](USULAN_METODE_B22D_20261223.md).
M-A (V1b asli) jalur utama, M-B (pelonggaran owner) cadangan. Batas menunggu Helipod tercapai saat review
alat selesai, dan tiketnya belum dijawab. Menurut [keputusan owner](https://github.com/2013tib-droid/Xauusd/pull/205#issuecomment-7974536161)
B22d sekarang memakai **M-B**. Metode baru terkunci lewat pra-registrasi yang disetujui tertulis. Bagian "Keputusan pengukuran"
di bawah adalah latar sebelum keputusan itu. Pada M-B, plafon 1,0 s menggantikan
0,1 s hanya untuk sampel jendela sebelum sampel terakhirnya.

[`Seri-B22d.ps1`](Seri-B22d.ps1) menjalankan urutan di bawah dan menggantikan blok perintah manual.
**Review IQA alat ini selesai pada `e2953f4`** ([review A](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-7990729934), [review B](https://github.com/2013tib-droid/Xauusd/pull/206#issuecomment-7990741228)): layak merge dengan syarat.
**Alat ini belum pernah dijalankan di VPS.** Memiliki alat bukan izin memakainya. Perubahan alat sesudah SHA itu perlu dicek IQA lagi.

**Persiapan sebelum persetujuan, tanpa memulai seri.**
1. Worktree bersih `C:\QuantLab\wt-b22d` (detached) pada SHA merge yang disetujui.
2. `C:\QuantLab\config\vps.config.b22d.psd1`: salinan config B22c, hanya `evidence\b22c` diganti `evidence\b22d`.
3. Isi salinan [contoh pra-registrasi](pra-registrasi-b22d.example.psd1) di luar worktree. Jadwal reboot
   harus 1–3 jam sesudah Pasang, jadi Pasang dijalankan dalam jendela waktu yang cocok dengan jadwal itu.
4. Operator membandingkan XML kedua task B22c di arsip privat dengan `Baca-Tugas`, `Cek-TaskLanjut` dan `Cek-TaskReboot`
   di `Transisi-B22d.ps1`. Baca-saja, tanpa operasi baru. Yang dibandingkan: `MultipleInstancesPolicy`, `Repetition`, `Delay`,
   `StartBoundary`, `LogonType`, `RunLevel`, `RestartOnFailure`, `StartWhenAvailable`, `Command` dan bentuk `Arguments`.
   Laporkan hasilnya ke IQA tanpa identitas host. Nama task, jalur dan jadwal memang berbeda.
   Bila bentuk lainnya tidak akan lolos pemeriksaan itu, berhenti: perbaikan alat mengubah `AlatSha`.
5. IQA dan owner menyetujui SHA-256 berkas itu secara tertulis. Mengubah isinya berarti meminta persetujuan baru.

~~~powershell
$alat = 'C:\QuantLab\wt-b22d\reports\fase6_20261219\Seri-B22d.ps1'
$pra = @{ PraRegistrasi = 'C:\QuantLab\config\pra-registrasi-b22d.psd1'; PraRegistrasiSha256 = '<hash yang disetujui>' }
& $alat -Langkah Pasang @pra -IzinOwner -PersetujuanIqa '<tautan komentar>' -PersetujuanOwner '<tautan komentar>'
~~~

| Langkah | Kapan | Yang dilakukan |
|---|---|---|
| `Pasang` | Sekali, sesudah semua persetujuan | Memeriksa semua prasyarat, membekukan pra-registrasi, memulai seri, memeriksa sampel pertama |
| `Tugas` | Segera sesudah Pasang | Mendaftarkan task lanjut, mengujinya (`SUDAH_JALAN`), memasang skrip dan task reboot, lalu memeriksa XML keduanya dengan pemeriksaan yang sama dengan Verifikasi. Bila gagal, task reboot dinonaktifkan |
| `Verifikasi` | Sesudah reboot. M-A: sampel kedua pascaboot. **M-B: sampel pertama sesudah T0 + 600 s** | Memanggil `Transisi-B22d.ps1`, baca-saja |
| `Salin` | Hanya bila Verifikasi **terakhir** OK, dan baris terakhir ≥ baris pertama + 24 jam | Satu salinan formal ber-hash |
| `Nilai` | Sekali | Validator dengan metode dari pra-registrasi. PASS hanya sah bila Verifikasi terakhir OK, metodenya sama, dan CSV-nya awalan CSV formal. Exit 2 berarti AUTO-FAIL atau `HASIL_TIDAK_SAH` |
| `Tutup` | Sesudah disposisi IQA dan izin owner | Menonaktifkan task, menghentikan hanya proses B22d, mengarsipkan |

Skrip reboot menolak berjalan tanpa `state\b22d\tugas-ok.txt`, yang hanya ditulis Tugas sesudah semua pemeriksaannya lolos.
Bila Tugas melaporkan `TASK REBOOT MUNGKIN MASIH AKTIF`, nonaktifkan `QuantLab-B22d-Reboot` secara manual.

**Tutup yang gagal bisa meninggalkan task reboot aktif.** Tutup mengekspor XML sebelum menonaktifkan task. Bila ekspor itu
galat, Tutup berhenti dengan exit 1 tanpa menyebut bahwa task reboot masih aktif. Karena itu, bila Tutup gagal, terutama
sebelum jadwal reboot, segera jalankan perintah ini dan pastikan keluarannya `Disabled` untuk kedua task:

~~~powershell
foreach ($n in 'QuantLab-B22d-Reboot', 'QuantLab-B22d-Lanjut') {
    Disable-ScheduledTask -TaskName $n | Out-Null
    '{0} {1}' -f $n, (Get-ScheduledTask -TaskName $n).State
}
~~~

Catat kegagalan dan tindakan manual itu, lalu laporkan ke IQA dan owner. Perintah ini mengubah VPS,
jadi minta izinnya kepada owner bersamaan dengan izin Pasang, supaya tidak perlu menunggu saat dibutuhkan.

**Urutan Verifikasi, Salin dan Nilai.** Alat tidak mencegah urutan yang salah, dan akibatnya seri yang baik bisa terbuang.
1. Verifikasi dijalankan selagi kedua kolektor masih aktif (sebelum 30 jam). Bila gagal karena sebab sementara, ulangi
   sampai OK **sebelum** Salin. Simpan semua folder `verifikasi-*` dan laporkan setiap yang gagal beserta alasannya ke IQA.
2. Jangan menjalankan Salin bila Verifikasi terakhir gagal. Salin hanya bisa sekali, dan Verifikasi OK sesudahnya memuat CSV
   yang lebih panjang, sehingga Nilai memberi `VERIFIKASI_BUKAN_AWALAN_SERI`.
3. Sesudah Salin, jangan menjalankan Verifikasi lagi. Hasil terakhir yang gagal membuat Nilai memberi `HASIL_TIDAK_SAH`
   dan kesempatan sekali itu habis.

**Hasil formal hanya baris `HASIL` di `state\b22d\seri-b22d.log`.** Bila Nilai memberi `HASIL_TIDAK_SAH`, paket `vps-acceptance-*`
tetap bisa memuat `AUTO-PASS`, dan pada M-A penilai L8 membaca baris itu. Cocokkan paket dengan baris `HASIL` sebelum
memakainya. Keluaran validator yang dijalankan di luar `Seri-B22d.ps1` bukan hasil formal.

Log Nilai memuat hash pra-registrasi. IQA mencocokkannya dengan komentar persetujuan.

Bila `Pasang` atau `Tugas` gagal di tengah jalan, alat berhenti tanpa membersihkan. Jangan mengulang.
Laporkan ke IQA dan owner, karena satu keputusan hanya berlaku untuk satu seri. `REBOOT_ABORT`, `NO_FRESH_SAMPLE`
dan alasan lain di `state\b22d\reboot-gagal.log` berarti reboot tidak terjadi dan jadwal tidak boleh digeser.
Pemeriksaan manual di [B22D_BLOCKER §3](B22D_BLOCKER_20261222.md) tetap wajib dan hanya bisa menggagalkan.

## Keputusan pengukuran

Basis main `a015f6b`, [PR #194](https://github.com/2013tib-droid/Xauusd/pull/194)
dan [laporan operator](https://github.com/2013tib-droid/Xauusd/pull/194#issuecomment-7911204359).
Pada 21 Des 2026, sampel terakhir sebelum reboot 11:31:02.8989017Z
memberi tenggat **11:41:02.8989017Z**. Event 12 terjadi 11:31:15.8348384Z.
Dua peer diagnostik sekitar +0,978 s mendukung adanya selisih nyata.
Time-Service 37/35 sekitar 11:33:20.03Z dan LI 0 menunjukkan penerimaan
waktu. Koreksi jam belum selesai. Baris 23 pada 11:33:20.6854513Z
(gap 137,7865496 s) masih +0,978997 s. Sekitar 11:38Z nilainya −0,0637 s.
Penurunan tanpa event step konsisten dengan koreksi bertahap. Data ini
tidak membuktikan penyebab perangkat keras atau detik tepat konvergensi.
Stripchart mengukur terhadap peer pertama, yang bisa berbeda dari sumber
aktif. Latensi asimetris dan resolusi CSV enam desimal membatasi interpretasi.

[Checklist V1b](../../deployment/vps/docs/ACCEPTANCE_CHECKLIST.md) dan
[runbook instalasi](../../deployment/vps/docs/INSTALL_RUNBOOK.md) berlaku.
B22c tidak layak PASS meskipun verifikasi lama OK. Ini kesimpulan dari
bukti dan kode, tanpa menjalankan Nilai. Pertahankan baris 23 dan seluruh seri.

Review IQA independen dalam sesi ini menahan seleksi berdasarkan hasil.
Menunggu peer terdaftar dan LI 0/1/2 memakai status lokal. Mengukur offset
lalu membuang nilai yang gagal dari seri akan memilih sampel berdasarkan
hasil. Karena itu **first_in_limit hanya diagnostik** pada CSV lengkap.
Cari pengamatan pertama setelah Event 12 dengan peer sah, synced=True,
offset terukur berhingga dan |offset_s| < min(0.1, TargetOffsetS) dalam
600 detik dari baris terakhir pra-reboot. Konfirmasi boot pada baris berikutnya.
Tidak ada polling NTP tambahan, reset tenggat atau penggantian sampel.
Setiap pelanggaran offset tetap gagal. IQA proyek perlu memutuskan secara
prospektif apakah ada fase pemulihan terpisah dan bagaimana semua pengamatan
dinilai. Alternatif untuk ditinjau adalah waktu sampel formal yang ditetapkan
sebelum reboot tanpa melihat hasil. Keduanya belum disetujui.

## Urutan bersyarat untuk operator

1. Tunggu disposisi IQA dan owner atas B22c, penutupan terpisah yang sah,
   persetujuan metode dan kode, merge, serta izin eksplisit seri dan reboot.
   Jangan pakai skrip transisi host atau launcher B22c untuk B22d. Tahan bila
   alat B22d belum ditinjau IQA.
2. Ikuti prasyarat [B22c](RUNBOOK_B22C.md) dengan worktree bersih pada SHA
   yang disetujui, konfigurasi salinan yang hanya mengganti Paths.Evidence,
   direktori lokal baru kosong tanpa tautan dan identitas B22d terisolasi.
   Cocokkan hash, peer, target, Windows PowerShell 5.1, bahasa w32tm, Event 12,
   akses S4U, ketiadaan simulasi dan proses lama. K2 tetap. Simpan baris awal.
3. Interval 300 s, durasi proses 30 jam. Hanya satu startup IgnoreNew tanpa
   retry dan satu reboot terjadwal 1–3 jam setelah awal. Ikuti batas 360 s
   menunggu sampel baru dan umur 0–10 s di §2 B22c. Batalkan bila sumber,
   sinkronisasi atau offset gagal. Jangan ubah jadwal untuk mengejar PASS.
4. Cocokkan XML dan event eksekusi aktual, tepat satu Measure dan satu cek
   silang dengan jalur, argumen serta PID yang benar. Periksa dua CSV utuh,
   jalan.log, reboot.log, lanjut.log (START, semua CHECK, RECHECK termasuk
   offset, setiap retry, BOOT_CONFIRM, APPEND/FAIL), errors.log bila ada,
   event jam dan boot. Status lokal CHECK tidak menjalankan stripchart.
   Seluruh offset terukur tetap ada di log pemulihan atau CSV. Periksa APPEND
   sebelum atau tepat tenggat, termasuk bila operasi I/O terlambat.
5. **Verifikasi wajib** pada salinan penuh terkini. M-A: setelah sampel kedua
   pascaboot. M-B: setelah sampel pertama sesudah T0 + 600 s. Di dalam blok Verifikasi sebelum status sukses, gunakan Event 12
   terbaru dari System/Kernel-General yang sudah dicocokkan dengan reboot.
   Salin log lengkap `clock-series-<host>.csv.lanjut.log` dari seri yang sama
   sebagai `$resumeSnapshot`. Cocokkan identitas, prefiks dan hash kedua salinan.
   Jalankan dalam proses PowerShell yang sama dengan error terminating.

~~~powershell
$ErrorActionPreference = 'Stop'
& (Join-Path $wt 'reports\fase6_20261219\Assert-B22RebootSeries.ps1') -ConfigPath $cfg -ClockCsv $snapshot -ResumeLog $resumeSnapshot -Event12Utc ($event12.TimeCreated.ToUniversalTime().ToString('o')) -Metode $metode   # 'M-A' atau 'M-B' dari pra-registrasi
~~~

   Ambil `$event12` dengan jendela UTC sebagai string XPath
   (`TimeCreated[@SystemTime>='…Z']`), bukan `StartTime` UTC di
   `-FilterHashtable`. Get-WinEvent membaca nilai itu sebagai waktu lokal dan
   di host UTC+8 jendelanya bergeser −8 jam. Lihat
   [§3 pemulihan jam](PEMULIHAN_JAM_B22D.md#3-pemeriksaan-minimum-baca-saja-untuk-operator).

   Exception menggagalkan Verifikasi. Jangan menangkap lalu meneruskan ke OK.
   [`Transisi-B22d.ps1`](Transisi-B22d.ps1) `-Langkah Verifikasi` menjalankan
   langkah ini dan pemeriksaan berkas langkah 3–4 dengan `-ConfigPath`, `-ConfigSha256`, `-RebootScriptSha256` dan `-RebootUtc`
   (jadwal UTC berakhiran Z). Alat ini belum disetujui untuk operasi. Lihat
   [batas dan prasyaratnya](B22D_BLOCKER_20261222.md). Skrip Transisi B22c
   tidak memanggil guard. Abaikan OK-nya untuk B22d. Guard tidak menerbitkan OK, memeriksa satu
   reboot terjadwal dan memerlukan dua sampel pada boot baru. Nilai
   UNCONFIRMED berarti bukti belum cukup. Nilai first_in_limit=TIMEOUT_600S berarti tidak ada
   offset lolos yang teramati sampai batas saat seri sudah mencapai batas.
6. Sesudah baris terakhir ≥ UTC pertama + 24 jam dengan presisi penuh, ikuti
   [#173](PERSIAPAN_PENILAIAN_B22.md) pada salinan baru. Arsipkan kedua CSV,
   semua log, XML, hash, manifes dan pernyataan owner tanpa resync. Nilai
   termasuk kemungkinan preflight V2 memerlukan izin terpisah. Tunggu
   disposisi IQA dan izin owner sebelum Tutup.

## Kontingensi

| Gejala | Tindakan |
|---|---|
| B22, baris 227 kosong | Simpan errors.log dan semua percobaan. Hanya retry bawaan satu kali untuk offset tak terukur setelah 60 s bila anggaran cukup. Kosong, penanda atau nonfinite tetap gagal di CSV. |
| B22b, baris 20 tanpa sync, boot CIM bergeser | Periksa peer, LI dan Event 12. CIM hanya diagnostik. Tahan jika event hilang, berubah atau urutan salah. |
| B22c, offset tinggi walau synced | Simpan nilai awal, cek silang dan seluruh pemulihan. Laporkan kegagalan meski pulih sebelum 600 s. Tanpa perlakuan khusus baris pertama. |
| Timeout, gap di luar (0,600], APPEND hilang, PID parsial/ganda | Catat UTC, baris, PID, command line, log dan hash. Tahan, eskalasi ke IQA/owner. Exit 0 task tidak membuktikan keberhasilan. |

Pada setiap kegagalan, hentikan prosedur penerimaan. Jangan hentikan seri,
resync, mengedit atau menggabungkan CSV, mengulang task/Pasang, atau
menjalankan seri pengganti. Uji sintetis Linux tidak membuktikan perilaku
WMI, S4U, W32Time, latensi I/O, ataupun balapan peluncuran simultan di Windows.

## Kontrak guard dan regresi sebelum integrasi

- Gunakan header `utc,boot_utc,source,synced,offset_s` persis dalam urutan
  ini. Setiap record Measure terdiri dari lima field pada satu baris dengan
  terminator LF atau CRLF. Koma dalam kutipan dan kutip ganda ter-escape
  diperbolehkan. Baris kosong, multibaris atau terpotong menggagalkan verifikasi.
- Wajib satu START dan satu APPEND dari satu reboot, tanpa FAIL. Bila
  `-ResumeLog` dihilangkan, jalur default adalah `<ClockCsv>.lanjut.log`.
  Timestamp awal baris START menetapkan sisa anggaran hingga UTC terakhir
  pra-reboot + 600 detik. Timestamp awal baris APPEND adalah waktu selesai
  AppendAllText, sedangkan `utc=` adalah waktu sampel pertama pascaboot.
  Cocokkan juga `boot=` dengan Event 12. `elapsed_ticks` dan `budget_ticks`
  memakai satuan TimeSpan 100 ns. Batas inklusif pada kedua jam. Bila
  terlewat atau terjadi rollback terdeteksi, pertahankan baris, APPEND
  dan FAIL. Jangan melengkapi log lama B22c dengan nilai buatan.
- Dua baris pascaboot memakai nilai boot yang disimpan Measure. Pemeriksaan
  BOOT_CONFIRM dan pembacaan independen Event 12 di wrapper tetap wajib.
  Guard memeriksa bukti waktu START/APPEND dan menerima Event 12 dari pemanggil.
  Guard tidak membaca event Windows sendiri.
- Jalur CI `vps-python-lock.yml` di windows-2022 memilih `acceptance_`.
  Tes `test_acceptance_b22d_*` memastikan powershell.exe 5.1, lalu
  menjalankan salinan sementara Measure dan wrapper sintetis guard.
  Untuk reproduksi terisolasi gunakan
  `python -m pytest deployment/vps/tests/test_vps_deployment.py -v -k acceptance_b22d`.
  Pastikan tidak ada skip. CI ini tidak menjalankan skrip transisi VPS.
- Sebelum operasi, ulangi matriks pada salinan wrapper host di Windows
  PowerShell 5.1 dengan dependensi host disimulasikan. Kontrol valid harus
  menghasilkan satu OK interim dan exit 0. Kasus offset tinggi lalu pulih,
  offset invalid atau tepat ambang, peer/LI gagal, CSV rusak, Event 12 berubah,
  APPEND hilang/terlambat, rollback, guard hilang dan PID parsial/ganda harus
  exit nonzero tanpa OK. Simpan semua alasan termasuk nomor baris pertama,
  stdout/stderr, hash dan exit code. Bila memakai proses anak, periksa exit
  secara eksplisit. Uji peluncuran serentak secara terpisah pada replika
  terotorisasi. Hanya satu pasangan proses boleh tercipta.

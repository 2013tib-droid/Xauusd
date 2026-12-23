# B22d — verifikasi pemulihan jam setelah reboot

**Draft / HOLD.** Tidak ada izin memulai seri, menghentikan B22c, mengubah
VPS atau menjalankan Nilai. Feature freeze berlaku. S15, V0a, L8, pilot,
historical backtest dan trading tetap HOLD/NO-GO.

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

## Metode (pembaruan 23 Des 2026, #205)

IQA dan owner memutuskan metode di [#205](https://github.com/2013tib-droid/Xauusd/pull/205):
**M-A** (V1b asli, jam awal diperbaiki penyedia) adalah jalur utama. **M-B** adalah cadangan
dengan definisi pengganti IQA yang diterima owner: jendela (T0, T0 + 600 s] menurut `utc`,
|offset| < 1,0 s di jendela termasuk RECHECK dan RETRY_OFFSET, sampel terakhir di jendela dan
semua sampel di luar jendela < min(0,1; `TargetOffsetS`), tepat satu reboot. M-B adalah
pelonggaran teks V1b dan penerimaan risiko owner, bukan perbaikan teknis. Hasilnya "PASS metode
M-B", bukan PASS V1b asli. Metode dipilih menurut tabel jalur #205 §5 dan dikunci di
praregistrasi sebelum Pasang. Satu seri per keputusan: FAIL di bawah M-A tidak membuka M-B, dan
FAIL di bawah M-B tidak diulang tanpa keputusan IQA dan owner yang baru.

Bagian "Keputusan pengukuran" di atas tetap berlaku untuk M-A. Di bawah M-B, baris seperti
baris 23 B22c tidak lagi otomatis gagal selama < 1,0 s dan sampel terakhir di jendela < 0,1 s.
B22c sendiri tetap AUTO-FAIL dan tidak dinilai ulang.

Alat (semua draft, belum disetujui untuk operasi):

| Alat | Isi |
|---|---|
| [`Operasi-B22d.ps1`](Operasi-B22d.ps1) | `-Langkah Pasang/Tugas/Salin/Nilai/Tutup` dengan gerbang izin owner. Pasang menulis praregistrasi (metode, SHA alat, hash dokumen metode, jadwal reboot, hash alat, 360/600/1,0/0,1) sebelum baris pertama. Nilai memakai metode praregistrasi, bukan argumen pemanggil, dan hanya bisa dijalankan sekali. |
| [`Lanjut-SeriJam-B22d.ps1`](Lanjut-SeriJam-B22d.ps1) | Peluncur, salinan peluncur B22c dengan jalur B22d. Sama untuk kedua metode. |
| [`Reboot-B22d.ps1`](Reboot-B22d.ps1) | Blok reboot §2 B22c dengan jalur B22d. Tugas menyalinnya byte per byte ke `C:\QuantLab\tools`. |
| [`Transisi-B22d.ps1`](Transisi-B22d.ps1) | Verifikasi pascareboot, `-Metode` wajib dan harus sama dengan praregistrasi. |
| [`Assert-B22RebootSeries.ps1`](Assert-B22RebootSeries.ps1) | Guard #195, `-Metode M-A` (default) atau `M-B`. Pada M-B guard juga tidak lulus sebelum ada sampel dengan `utc` > T0 + 600 s (usulan tambahan, menunggu IQA). |
| [`Test-QuantLabVpsAcceptance.ps1`](../../deployment/vps/scripts/Test-QuantLabVpsAcceptance.ps1) | Validator, `-MetodeJam M-A` (default, V1b asli) atau `M-B` dengan `-ResumeLog`. |

## Urutan bersyarat untuk operator

1. Tunggu disposisi IQA dan owner atas B22c, penutupan terpisah yang sah,
   persetujuan metode dan kode, merge, serta izin eksplisit seri dan reboot.
   Jangan pakai skrip transisi host atau launcher B22c langsung untuk B22d.
   Tahan bila alat B22d belum ditinjau. Sebelum Pasang, IQA dan owner menyetujui
   tertulis label metode, hash dokumen metode, SHA alat dan jadwal reboot UTC.
2. `Operasi-B22d.ps1 -Langkah Pasang -Metode <M-A|M-B> -Sha <SHA alat> -DokumenMetodeSha256 <hash> -RebootUtc <Z> -IzinOwner`.
   Ini mengikuti prasyarat [B22c](RUNBOOK_B22C.md): worktree bersih `wt-b22d` pada SHA
   yang disetujui, konfigurasi salinan B22c yang hanya mengganti Paths.Evidence,
   direktori lokal baru kosong tanpa tautan, task B22c nonaktif, tanpa pending reboot,
   Event 12 cocok dan jam siap. Praregistrasi ditulis ke `state` sebelum peluncuran dan
   disalin ke `evidence\b22d\praregistrasi.txt` sesudah baris pertama. K2 tetap.
3. `Operasi-B22d.ps1 -Langkah Tugas -RebootUtc <Z sama dengan praregistrasi> -IzinOwner`.
   Interval 300 s, durasi proses 30 jam. Hanya satu startup IgnoreNew tanpa
   retry (diuji SUDAH_JALAN) dan satu reboot terjadwal 1–3 jam setelah baris pertama.
   Ikuti batas 360 s menunggu sampel baru dan umur 0–10 s di §2 B22c. Batalkan bila sumber,
   sinkronisasi atau offset gagal. Jangan ubah jadwal untuk mengejar PASS.
4. Cocokkan XML dan event eksekusi aktual, tepat satu Measure dan satu cek
   silang dengan jalur, argumen serta PID yang benar. Periksa dua CSV utuh,
   jalan.log, reboot.log, lanjut.log (START, semua CHECK, RECHECK termasuk
   offset, setiap retry, BOOT_CONFIRM, APPEND/FAIL), errors.log bila ada,
   event jam dan boot. Status lokal CHECK tidak menjalankan stripchart.
   Seluruh offset terukur tetap ada di log pemulihan atau CSV. Periksa APPEND
   sebelum atau tepat tenggat, termasuk bila operasi I/O terlambat.
5. **Verifikasi wajib** pada salinan penuh terkini setelah sampel kedua
   pascaboot. Di dalam blok Verifikasi sebelum status sukses, gunakan Event 12
   terbaru dari System/Kernel-General yang sudah dicocokkan dengan reboot.
   Salin log lengkap `clock-series-<host>.csv.lanjut.log` dari seri yang sama
   sebagai `$resumeSnapshot`. Cocokkan identitas, prefiks dan hash kedua salinan.
   Jalankan dalam proses PowerShell yang sama dengan error terminating.

~~~powershell
$ErrorActionPreference = 'Stop'
& (Join-Path $wt 'reports\fase6_20261219\Assert-B22RebootSeries.ps1') -ConfigPath $cfg -ClockCsv $snapshot -ResumeLog $resumeSnapshot -Event12Utc ($event12.TimeCreated.ToUniversalTime().ToString('o')) -Metode $metodePraregistrasi
~~~

   Ambil `$event12` dengan jendela UTC sebagai string XPath
   (`TimeCreated[@SystemTime>='…Z']`), bukan `StartTime` UTC di
   `-FilterHashtable`. Get-WinEvent membaca nilai itu sebagai waktu lokal dan
   di host UTC+8 jendelanya bergeser −8 jam. Lihat
   [§3 pemulihan jam](PEMULIHAN_JAM_B22D.md#3-pemeriksaan-minimum-baca-saja-untuk-operator).

   Exception menggagalkan Verifikasi. Jangan menangkap lalu meneruskan ke OK.
   [`Transisi-B22d.ps1`](Transisi-B22d.ps1) `-Langkah Verifikasi` menjalankan
   langkah ini dan pemeriksaan berkas langkah 3–4 dengan `-Metode`, `-ConfigPath`, `-ConfigSha256`, `-RebootScriptSha256` dan `-RebootUtc`
   (jadwal UTC berakhiran Z). Pada M-B, jalankan Verifikasi sesudah ada sampel dengan
   `utc` > T0 + 600 s (sekitar T0 + 900 s dengan irama 300 s). Sebelum itu guard gagal dengan
   `JENDELA_M_B_BELUM_LEWAT`, karena sampel terakhir di jendela belum pasti. Kegagalan itu
   bukan alasan mengulang task atau reboot. Alat ini belum disetujui untuk operasi. Lihat
   [batas dan prasyaratnya](B22D_BLOCKER_20261222.md). Skrip Transisi B22c
   tidak memanggil guard. Abaikan OK-nya untuk B22d. Guard tidak menerbitkan OK, memeriksa satu
   reboot terjadwal dan memerlukan dua sampel pada boot baru. Nilai
   UNCONFIRMED berarti bukti belum cukup. Nilai first_in_limit=TIMEOUT_600S berarti tidak ada
   offset lolos yang teramati sampai batas saat seri sudah mencapai batas.
6. Sesudah baris terakhir ≥ UTC pertama + 24 jam dengan presisi penuh, ikuti
   [#173](PERSIAPAN_PENILAIAN_B22.md) pada salinan baru:
   `Operasi-B22d.ps1 -Langkah Salin`, lalu `-Langkah Nilai -IzinCakupanOwner` sekali saja
   (validator dengan `-MetodeJam` dari praregistrasi). Arsipkan kedua CSV,
   semua log, XML, hash, manifes dan pernyataan owner tanpa resync. Nilai
   termasuk kemungkinan preflight V2 memerlukan izin terpisah. Tunggu
   disposisi IQA dan izin owner sebelum `-Langkah Tutup -IzinOwner`, yang
   menghentikan proses B22d terverifikasi dan menonaktifkan (tidak menghapus) kedua task.

## Kontingensi

| Gejala | Tindakan |
|---|---|
| B22, baris 227 kosong | Simpan errors.log dan semua percobaan. Hanya retry bawaan satu kali untuk offset tak terukur setelah 60 s bila anggaran cukup. Kosong, penanda atau nonfinite tetap gagal di CSV. |
| B22b, baris 20 tanpa sync, boot CIM bergeser | Periksa peer, LI dan Event 12. CIM hanya diagnostik. Tahan jika event hilang, berubah atau urutan salah. |
| B22c, offset tinggi walau synced | Simpan nilai awal, cek silang dan seluruh pemulihan. Di bawah M-A laporkan kegagalan meski pulih sebelum 600 s. Di bawah M-B nilai itu dinilai dengan plafon 1,0 s dan aturan sampel terakhir, tanpa perlakuan lain. |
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

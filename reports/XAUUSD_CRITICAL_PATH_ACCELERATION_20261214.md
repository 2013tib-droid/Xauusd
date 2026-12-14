# PAKET-6-20261214 · Jalur kritis 14 Desember

Snapshot awal main 5644a43e89d02da526f4baac828788460df2dca2, log 1.57. GitHub API pada 14 Des UTC menunjukkan nol PR terbuka. Urutan merge terbaru #86 (sprint), #84 (Drive), #85 (L8), #91 (OSS-D). Situs & Uji 49195114367 masih berjalan saat pemeriksaan awal, run 49189138150 dan 49189138093 sukses pada pendahulu #84. [Halaman publik](https://2013tib-droid.github.io/Xauusd/progres.html) memuat v1.56, belum v1.57 saat diambil. Publikasi ulang perlu dicek setelah deploy.

02A lulus terbatas, 02B engineering terbatas dan data belum qualified. 03A desain, 03B/C QA terbatas sintetis. 04 BLOCKED. 05A sintetis, 05B integrasi terbatas dengan UAT Windows tersisa, 05C native gagal. Profitabilitas UNKNOWN, sinyal dan paper/live NO-GO.

## Graf dan batas otorisasi

Panah berarti prasyarat, tanda + berarti semua masukan diperlukan. Dasar resmi ada di [log §2a–3](../XAUUSD_MASTER_PROJECT_LOG.md), [Phase 04](../docs/PHASE_04_INTEGRATION.md) dan [pilot §1](../docs/PHASE_05C_PILOT_2JAM_RUNBOOK.md).

- A pendek sesuai L5 log terkini. Hak + provenance → M15 development terisolasi → cakupan, kontrak bar dan D-TZ per hash + disposisi B19 oleh kustodian → izin tertulis L5 → diagnostik 2020–22 saja. B19 tidak memberi analis akses 2026. L5 opsional terhadap 04.
- A formal. Hak → izin akuisisi sesuai cakupan → tick lengkap + zona + validasi harga independen → P2. Kalender → P3. Simulator dan keputusan skip → P4. Spec dan biaya → P5. Perubahan gate terpisah + review dan freeze ulang → P6. Kunci P7 terus aktif. P2–P7 + protokol/registry + keputusan riset → minta B5/P1 → cek ulang seluruh P sebelum 04. D-SCOPE belum mengubah jalur tick.
- B. Host stabil → W-NAT/L8 + jam tepercaya + MT5 demo + kapasitas lokal → safety §1–4 → B9 tertulis → hanya jendela diagnostik. Cabang penyimpanan paralel untuk arsip Drive → B4 recovery → penulis aman + izin data → restore independen B7. B7 wajib paling lambat hari ke-24 sejak collector mulai, bukan syarat baru untuk dua jam. B4 sendiri tidak membuktikan B7.

## Pekerjaan minimum dan bukti

Rujukan pada SHA awal. M = [matriks](XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) baris ID terkait, L = log §2a, D = [Cloud 4](XAUUSD_CLOUD4_DATA_20261212.md), G = [Cloud 1](XAUUSD_CLOUD1_DRIVE_REVIEW_B7_20261212.md), S = [sprint](XAUUSD_ACCELERATION_SPRINT_20261213.md), W = [L8](XAUUSD_L8_NATIVE_RELIABILITY_20261212.md). A historis, B realtime, T trading, I integrasi. Kolom terakhir menunjukkan izin owner untuk langkah terkait dan paralelisme lintas jalur. Angka petugas adalah Paket. QA berarti pemeriksa independen.

|ID · jalur|Status dan bukti|Petugas / lingkungan|Dependensi → kerja minimum dan syarat diterima|Izin / paralel|
|---|---|---|---|---|
|B18 A|parsial D B18 #77|2+5 lokal|M1 a5d935ee… Athens terbatas → uji M15 335d2db9… DST/W23 dan keputusan per hash|ya / ya|
|D-01 A|open D Holdout|2+kustodian privat|mandat → partisi fisik, ACL dan penolakan sebelum I/O terbukti|ya / ya|
|D-02 A|open D kontrak bar|2+5 staging|input sah → schema cloud4-bars, hash induk/turunan dan presisi cocok|ya data / ya|
|B19 A|open D B19|2+kustodian privat|mandat sempit → pembanding independen UTC/BID dan disposisi tertulis kedua anomali|ya / ya|
|B5/L5 A|blocked L5|owner+5 lokal|graf A pendek → izin bertanggal, rentang dan hash tepat|ya / setelah A pendek|
|B2 A|blocked D tick/M5|2+5 provider/lokal|hak dan izin → isi kekosongan 2020–21, QA tick seluruh periode, M5/grid bila dipakai|ya / ya|
|B3 A|unqualified M B3|2 cloud/lokal|D3 → lisensi, waktu publikasi asli dan cakupan blackout diverifikasi QA|ya / ya|
|B6 A|pending M B6|4 dokumen|O-R1/D6 → bekukan aturan min-lot sebelum hasil|ya / ya|
|B16 A|#46 diterima, Q24 terbatas S|1+4 sintetis|D-B16 dan QA Q24-F1 untuk adaptive → replay skip konsisten, fixed tetap terpisah|ya kebijakan / ya|
|B17 A|open S C3|4+5 demo|ekspor GOLD → lengkapi biaya tertulis dan QA Q22-F1, profil cocok akun|ya bukti / ya|
|B5/04 A|P1–6 blocked D B5|owner+QA repo|graf formal → registry lengkap dan P1–7 lulus|ya / akhir|
|B21 A|open M W-NAT-06/07|owner+2 Win/Linux|pilih Linux atau unfreeze dan audit fsync/fcntl sebelum ingest Windows|ya / ya|
|B22 B|open M v1.50|5 Windows|jaringan sesuai → seri offset stabil dan sumber tepercaya|ya host / ya|
|B20 B|failed W ENV-PWSH-01|1+5 Windows|preflight → verifikasi fixture dan suite native lengkap|tidak untuk QA / sesudah preflight|
|B8/B13 B|DC-IQA-01 open W|1+5 Windows demo|B20 + EDR → recovery, watermark, liveness dan bridge terbukti di host|ya kontrak / gabung L8|
|B4 A/B arsip|OA-NAT-02 bersyarat, 03 open G dan #84|3+5 Windows Drive|izin lane → trace dan restore §9, QA disposisi versi|ya / serial host|
|B7 A/B arsip|belum terbukti G C1-20/25|3+owner penyimpanan terpisah|inventaris aman + writer + mandat → N6 dan restore penuh|ya / desain paralel|
|B9 B|NO-GO L7|owner Windows|safety dan host → izin spesifik dua jam|ya / akhir|
|B14 T|belum mulai M B14|owner demo/live|TRADING_PLAN §8 dan izin terpisah tiap tahap → bukti urutan dan ambang|ya / tidak|
|B15 I|#31 masuk M B15|owner GitHub|konfirmasi D5 tertulis bila belum tercatat|ya / ya|
|B11 I|M snapshot lama, #17/#18|6 GitHub|cek log gabungan dan check provenance pada PR relevan sebelum menyatakan enforcement|tidak / ya|

## Urutan yang disarankan

1. Dahulukan keputusan per hash dan mandat terbatas. Secara paralel 1 memeriksa EDR-L8-01..04, Q22-F1 dan Q24-F1, 2 menyiapkan pembanding dan kalender, 3 menilai recovery, 4 mencari bukti biaya. Seluruh hasil baru PENDING.
2. Satu sesi 5 untuk host, satu paket L8 bagi B8/B13/B20. Otomatiskan preflight, validasi skema sintetis, diff hash, cek registry dan CI. Tidak ada penutupan otomatis untuk keputusan atau bukti native.
3. Jangan ulang QA B1 (#46/D1), Q12-F1/F2 yang diterima terbatas Q24, atau hitungan Standard 12/12 TOLAK_MIN_LOT tanpa input baru. Snapshot lama B10/B12 dan label NOT STARTED B17 sudah tertinggal. Konsolidasi sizing 03BC-06 dan perluasan fitur opsional.
4. Setiap paket memakai branch dan ID unik. Pada eksekusi berikut yang diotorisasi, fetch main, cocokkan head PR, scope, artefak, jumlah tes, CI dan reviewer independen. Gabungkan substansi konflik dan seluruh entri, pilih versi setelah cek PR terbuka, samakan log, matriks dan web. Tidak merge paket lain. Tanpa bukti tetap PENDING.

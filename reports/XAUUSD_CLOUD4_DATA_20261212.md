# Cloud 4 · Isolasi historis dan kesiapan Phase 04

12 Desember 2026 · D-01 MEDIUM dan D-02 LOW tetap terbuka di laptop.
Phase 04 BLOCKED / NOT AUTHORIZED · pilot NO-GO · profitabilitas UNKNOWN.

## Bukti dan batas kesimpulan

Basis main 2bfa0ab (#75, v1.45). Saat pemeriksaan, #76–77 (v1.46–47),
#78 (Q21–23, v1.48), #79 (Native 1, juga v1.48) dan #80 (Native 2,
v1.49) terbuka. Pada 13 Des, #76–#80 sudah masuk main sebagai v1.46–v1.50. Basis rekonsiliasi #81 adalah `47928d1` (v1.50).
Status native di bawah dilaporkan owner, belum diverifikasi Cloud.

- [Round 2 §5](https://github.com/2013tib-droid/Xauusd/blob/47928d126b9087c3d09d9e6e60a381a1edfa472a/reports/XAUUSD_NATIVE_EXECUTION_20261212_R2.md),
  [audit dan hash_format](https://github.com/2013tib-droid/Xauusd/tree/47928d126b9087c3d09d9e6e60a381a1edfa472a/reports/owner_evidence_20261212_r2/data).
  Tiga SHA cocok dengan akuisisi menurut audit. Tidak ada hash ulang, pembacaan CSV atau perubahan asli di sesi ini.
- [Keputusan §7 dan B19 §6](https://github.com/2013tib-droid/Xauusd/blob/47928d126b9087c3d09d9e6e60a381a1edfa472a/reports/XAUUSD_OWNER_EXECUTION_20261212_MALAM.md),
  [readiness historis](XAUUSD_HISTORICAL_VALIDATION_READINESS.md),
  [Q10](XAUUSD_Q10_PHASE04_READINESS.md) dan [DATA](../docs/DATA.md).
  Q10-F1 mengesampingkan contoh lama yang menunjuk CSV gabungan.
  Filter tanggal terlambat karena diagnostik dapat membaca seluruh input.
- [03C](../docs/PHASE_03C_VALIDATION_PROTOCOL.md) dan [re-freeze v2](XAUUSD_PHASE04_PROTOCOL_REFREEZE.md)
  mengikat. Riwayat pemrosesan Maret 2026 tetap tercatat. Holdout historis
  terkunci dan hanya konfirmatori. Pemisahan tidak memulihkan status pristine.
  Uji prospektif 12 bulan perlu registrasi dan persetujuan tersendiri sebelum observasi.

## D-01 · Tata letak privat dan keputusan akses

Usulan lima root dengan ACL terpisah di luar checkout. Tanggal adalah
tengah malam UTC, awal inklusif dan akhir eksklusif. Batas adalah plafon
otorisasi, bukan klaim kelengkapan atau izin eksekusi.

| Root | Jendela atau alasan | Hak baca |
|---|---|---|
| development | [2020-01-01, 2023-01-01) | job development berizin |
| validation | [2023-01-01, 2025-01-01) | job validasi berizin, per fold |
| holdout | [2025-01-01, 2026-12-01) | terkunci, tanpa mount pipeline |
| quarantine | pelanggaran integritas, skema, waktu atau cakupan | deny, tinjauan kustodian berizin |
| unqualified | asal, lisensi atau QA belum lengkap | deny hingga keputusan independen |

Arsip asli immutable berada di luar kelima root. Segel seluruh
`XAUUSD_M15.csv` (df7bcb69…) termasuk ekor di luar protokol sampai
8 Des menurut metadata server. Jangan masukkan objek campuran ke katalog
pipeline. Bila kelak diizinkan, ekor tetap terisolasi di karantina dengan
ACL setara holdout. Gagal validasi mengisolasi seluruh batch, tanpa
menghapus bar, menyortir ulang, mengisi celah atau menerbitkan hasil parsial.

1. Broker akses memeriksa identitas proses, mandat bertanda tangan, kedaluwarsa,
   ID dan digest manifest yang disetujui di registri terpisah sebelum membuka objek.
   Tolak ID ganda, kunci JSON ganda, signature hilang, versi asing, cakupan
   berlebih, tujuan silang dan status selain qualified untuk data nyata.
   Manifest tidak memberikan izin sendiri.
2. Resolve ID ke objek immutable yang dipin. Mount read-only satu partisi
   per identitas tanpa akses arsip, cache bersama, wildcard, link, junction
   atau path dari pemanggil. Uji penolakan ACL dengan sentinel sintetis.
   Verifikasi SHA dan jumlah pada snapshot yang sama sebelum rilis.
3. Cek waktu kejadian dan ketersediaan UTC. Tahan bar yang baru tersedia
   tepat pada cut atau sesudahnya. Terapkan juga batas fold, embargo satu
   hari per sisi, warmup fitur tujuh hari dan censoring v2. Delapan fold
   12/3 bulan membutuhkan view terbatas yang disetujui terpisah.
   Tidak ada akses lintas root otomatis.
4. Tolak setiap kegagalan dengan kategori izin, metadata, digest, skema,
   waktu atau partisi. Catat ID keputusan, waktu UTC, aktor, versi, hasil
   dan alasan dalam jurnal append-only privat tanpa harga atau statistik tersegel.

## D-02 · Kontrak bar MT5

[Skema JSON 2020-12](../schemas/cloud4-bars.schema.json) per objek bar.
`provenance` menunjuk bukti immutable berisi broker, simbol, sisi BID,
semantik timestamp/spread, versi alat, waktu ekspor UTC, hak simpan,
SHA induk, keputusan zona, versi tzdata, transformasi dan reviewer.
Simpan manifest asli dan turunan terpisah dengan ID unik. SHA mengikat
byte masing-masing. Hitungan hanya untuk bar non-holdout yang diizinkan
(tanpa header), null untuk objek ditolak. Registri tersegel tetap privat.
Metadata belum lengkap tinggal di inventaris, jangan isi nilai rekaan.
Skema struktural memerlukan pemeriksaan registri dan aturan semantik di atas.
Tick dan kalender memerlukan kontrak sendiri.

ASCII adalah subset UTF-8. Cocokkan deklarasi dan BOM tepat sekali,
UTF-16 wajib BOM sesuai endian. Decode strict, tolak karakter pengganti,
header MT5 sembilan kolom TAB yang berubah, tanggal tidak kanonik, duplikasi,
urutan mundur atau angka rusak. Pertahankan CRLF, string desimal dan jam server.
Gunakan proyeksi UTC terpisah dengan zona terkonfirmasi, tolak gap/fold DST
tanpa bukti offset. Encode UTF-8 tanpa BOM, bandingkan teks penuh dan
round-trip ke encoding semula termasuk BOM secara byte demi byte.

[Model uji](../tests/test_cloud4.py) hanya menerima fixture yang dibangkitkan
ulang pada gerbang, UTC dan M15. Grant disimulasikan. Tidak ada loader,
ACL native, validasi DST lokal atau integrasi engine. Jalankan
`python -m pytest -q tests/test_cloud4.py` dengan pytest dan jsonschema
(tes skema dilewati bila dependensi kedua absen). Hasil lokal 28 lulus (26 awal ditambah dua kasus M15 yang selesai sebelum atau tepat pada batas akhir partisi),
termasuk dua batas partisi, input rusak, akses silang dan presisi teks.

## Matriks penerimaan historis

Semua kotak di bawah masih terbuka. Pemilik bukti mencatat referensi
dan reviewer sebelum menandai lulus.

| Cek | Bukti tersedia | Syarat penerimaan dan izin |
|---|---|---|
| [ ] M5 | tidak ada lokal | setujui sumber atau derivasi, verifikasi grid, sesi, gap dan rekonsiliasi M1 |
| [ ] M15 | dev 335d2db9… UTF-16LE BOM, validasi masih tercampur | buktikan cakupan UTC, pisahkan secara sah, verifikasi hash dan presisi |
| [ ] B2 tick | tidak ada lokal | hak akuisisi/simpan, bid/ask berurutan Jan 2020–Nov 2026, depth, timestamp, gap dan QA independen per partisi tersegel |
| [ ] B18 zona | #77 Athens hanya untuk SHA a5d935ee… M1, penjajaran 4/4 | konfirmasi M15 tersendiri termasuk 2020-W23, uji ulang 2023+ hanya bila diizinkan |
| [ ] Provenance | ekspor demo XMGlobal-MT5 2, tiga hash cocok | lengkapi bukti mesin, lisensi dan rantai induk ke turunan |
| [ ] Qualification | integritas awal, belum qualified | QA independen cakupan, OHLC, sesi, gap, spread, duplikat dan waktu tersedia. B3 kalender point-in-time dan B17 biaya/spec juga belum qualified |
| [ ] B19 | dua screenshot XM dilaporkan #77 | pertahankan bar 9 Agu 2021 dan 29 Jan 2026, catat disposisi kustodian |
| [ ] Lintas sumber | chart XM masih satu sumber | bandingkan OHLC M1/M15 provider independen pada interval UTC dan sisi harga sama, dokumentasikan selisih dan keputusan. Bagian 2026 perlu mandat khusus |
| [ ] Holdout | P7 aktif, D-01 terbuka | uji isolasi fisik, katalog, ACL dan larangan akses sebelum I/O, audit paparan tetap ada |
| [ ] B7 | rencana Round 2, restore sintetis #79 | NOT ESTABLISHED sampai bukti salinan independen dan restore terverifikasi, tenggat hari ke-24 sejak collector mulai |
| [ ] B5 | protokol v2, P1–P6 BLOCKED | selesaikan registry, review Q12/B16 dan keputusan biaya, izin tertulis, perubahan P6 terpisah serta re-freeze. Wajib P1–P7 PASS |

## Runbook Claude Laptop setelah persetujuan

1. Catat mandat owner, batas UTC, objek dan SHA lengkap dari hash_format,
   tindakan diizinkan, masa berlaku dan reviewer. Pin checkout bersih,
   versi alat, ruang staging privat dan bukti pemulihan. Uji fixture dan
   ACL dahulu. Berhenti bila ada akses ke arsip dari akun job.
2. Untuk mandat development saja, allowlist hanya objek tunggal yang
   disetujui. Jangan enumerasi direktori bersama. Kustodian memeriksa
   SHA sebelum/sesudah pada sumber read-only, membuat snapshot baru
   eksklusif, dan menghentikan proses jika berbeda. Jangan menjalankan
   cekdata pada berkas gabungan.
3. Lengkapi provenance dan zona per SHA. Dengan alat yang telah direview,
   validasi dan normalisasi sesuai D-02 di staging privat. Buat JSON per
   objek sesuai skema, cocokkan jumlah sah, digest dan batas UTC,
   lampirkan hasil round-trip serta daftar pengecualian privat.
   Bila gagal cabut mount, tahan staging di karantina, catat alasan.
4. Reviewer independen memeriksa bukti dan menandatangani manifest.
   Publikasikan snapshot baru secara atomik hanya setelah persetujuan,
   simpan versi sebelumnya untuk rollback lewat pencabutan ID baru.
   Kirim hanya referensi bukti tersanitasi. Jangan commit data.
5. Setelah mandat pemeriksaan, ikuti [checker Phase 04](../docs/PHASE_04_INTEGRATION.md)
   dengan manifest kualifikasi non-holdout tersendiri. Skema Cloud 4
   tidak menggantikan input checker. Exit nonnol berarti berhenti.
   Tidak ada backtest dalam prosedur ini.

**Keputusan owner yang masih diperlukan.** Tetapkan hak provider dan
akuisisi M5/tick/kalender, zona per SHA, disposisi B19, kebijakan ACL,
reviewer dan izin membuat turunan. L5 perlu izin tertulis tersendiri.
Utamakan ekspor validasi terpisah yang dijamin sumber. Membaca, menghitung
ulang hash, memecah file campuran atau memeriksa bagian B19 dalam holdout
**belum diotorisasi** dan memerlukan mandat kustodian khusus dengan batas
operasi dan audit tersendiri. Izin tersebut tidak membuka evaluasi holdout.
Persetujuan B5, re-freeze dan registrasi prospektif tetap terpisah.

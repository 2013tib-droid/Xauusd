# XAUUSD QuantLab · Paket 2 · Percepatan kualifikasi data historis

**Penanda PAKET-2-20261214** · 14 Desember 2026 · cloud Linux · basis main `5644a43e89d02da526f4baac828788460df2dca2` (merge #86, log v1.57).
Branch `claude/historical-readiness-20261214`. Saat sesi dimulai tidak ada PR terbuka.

**Phase 04 BLOCKED / NOT AUTHORIZED. Data historis NOT QUALIFIED. Backtest diagnostik (L5) BLOCKED. Holdout tetap tersegel.**
Paket ini tidak menaikkan satu pun gate. Ia menambah alat, fixture, tes dan prosedur, supaya pekerjaan yang
butuh owner bisa langsung dieksekusi begitu mandat diberikan.

Lingkup yang dipatuhi: tidak ada historical backtest, tidak ada pembacaan holdout, tidak ada unduhan data
berbayar, tidak ada unggahan data owner. Tidak ada perubahan pada simulator, realtime collector, Google Drive
atau broker sizing. Kode baru hanya ada di `xauusd/kualifikasi/`, dua berkas `configs/` dan tes `tests/test_kualifikasi_*`.

## 0. Temuan baru dari rekonsiliasi

1. **D-01 menyangkut validasi, bukan development.** Menurut [laporan native R2 §5](XAUUSD_NATIVE_EXECUTION_20261212_R2.md),
   berkas campuran `XAUUSD_M15.csv` (`df7bcb69…`) mencakup 2023-01-03 sampai 2026-12-08 server, yaitu
   **validasi 2023–2024 dan holdout**. Data development 2020–2022 sudah berupa berkas terpisah (`335d2db9…` M15,
   `a5d935ee…` M1). Sebab itu alat pemisah di paket ini mendukung tujuan `development` dan `validation`, dan selalu
   menolak `holdout`. L5 (2020–2022) tidak bergantung pada pemisahan D-01. Phase 04 rolling validation bergantung padanya.
2. **B19 terdiri dari dua bagian dengan status izin berbeda.** Bar 9 Agu 2021 01:45 server berada di jendela
   **development**, bukan holdout. Verifikasinya tidak butuh mandat holdout, hanya pembanding independen dan
   disposisi kustodian. Bar 29 Jan 2026 tetap di holdout dan tetap BLOCKED. Di B19 keduanya selama ini satu baris OPEN.
3. **Bar 9 Agu 2021 tidak sensitif terhadap pilihan zona Athens/NY+7.** Pada Agustus, `Europe/Athens` (EEST) dan
   `NY+7` (EDT+7) sama-sama UTC+3, jadi 01:45 server = **2021-08-08 22:45 UTC** (Minggu 18:45 New York, 45 menit
   setelah pembukaan sesi). Ini membuat pembandingan lintas sumber pada bar itu tidak bergantung pada D-TZ.
   Bar 29 Jan 2026 tidak dianalisis.
4. **Keputusan D-TZ hanya berlaku untuk satu SHA.** Keputusan owner (#77, v1.47) menyebut SHA M1 `a5d935ee…`.
   Untuk M15 `335d2db9…` dan data 2023+, zona masih PENDING. `configs/historical_readiness.json` mencatatnya per SHA,
   dan semua alat baru mewajibkan `--zona` eksplisit tanpa nilai bawaan.

## 1. Status seluruh blocker historis

Sumber mesin: [`configs/historical_readiness.json`](../configs/historical_readiness.json). Perintah
`python -m xauusd.kualifikasi kesiapan` memvalidasi checklist ini dan mengembalikan **exit 3 (BLOCKED, 15 gate belum VERIFIED)**.
Status VERIFIED ditolak bila tidak ada bukti atau verifikator independen. Nilai `BLOCKED` di tingkat dokumen tidak bisa
dilonggarkan oleh status item.

| ID | Status | Dasar | Yang menutup |
|---|---|---|---|
| B2 tick bid/ask | **BLOCKED** | Tidak ada akuisisi. NO QUALIFIED PROVIDER (02B-ALT/ALT2/HDR/HDR2) | Hak akuisisi dan simpan tertulis, snapshot 83 bulan, QA, lalu IQA |
| M5 | **NOT QUALIFIED** | Tidak ada M5 lokal | Agregasi M1→M5 dengan `kualifikasi.bar.agregasi`, hanya dari M1 yang zona dan provenance-nya qualified |
| M15 dev `335d2db9…` | **REPORTED** | Hash cocok menurut audit owner. Belum ada cekdata pada SHA ini dengan D-TZ yang berlaku | D-TZ per SHA, cekdata, rekonsiliasi terhadap agregasi M1 |
| B3 kalender | **NOT QUALIFIED** | Belum ada sensus otoritas. Host resmi ditolak proxy sesi ini (§4) | Sensus keluarga×bulan lengkap, karantina kosong, IQA |
| B18 M1 `a5d935ee…` | **REPORTED** (DECIDED owner) | Keputusan owner berdasar bukti 4/4 FOMC/NFP yang belum direproduksi independen | Reproduksi oleh sesi selain pengumpul bukti |
| B18 M15 `335d2db9…` | **PENDING** | Keputusan M1 tidak otomatis berlaku | Keputusan D-TZ tertulis untuk SHA ini, termasuk 2020-W23 |
| B18 2023+ | **PENDING** | Kondisional (#77) | Hanya dengan mandat validasi |
| B19-2021 | **PENDING** | Screenshot owner (O 1753,56 H 1753,56 L 1680,44 C 1680,44). Belum ada pembanding independen | Prosedur §6 |
| B19-2026 | **BLOCKED** | Holdout | Mandat kustodian khusus |
| D-01 | **PENDING** | Alat ada dan teruji sintetis (§5, 22 tes). Belum dieksekusi | Mandat owner, runbook §7, review independen |
| D-02 | **PENDING** | Kontrak Cloud 4. Normalisasi hanya sintetis | Penerapan pada partisi berizin dan round-trip byte |
| Provenance | **NOT QUALIFIED** | Lisensi, hak simpan, reviewer independen dan versi alat belum ada di manifest mana pun | Semua `PROVENANCE_WAJIB` terisi (`kualifikasi.manifest`) |
| Lintas sumber | **NOT QUALIFIED** | Satu sumber (XM) | Sumber kedua dengan akun atau izin (§2) |
| L5 | **BLOCKED** | Tanpa izin tertulis | D-TZ per SHA, izin tertulis, CSV development fisik (sudah ada) |
| B17 | **PENDING** | Komisi/slippage XM tertulis belum ada | Jawaban XM |
| B5 | **BLOCKED** | Protokol v2, P1–P6 BLOCKED | Izin tertulis, P1–P7 PASS |

Tidak ada item yang VERIFIED. Tidak ada status yang dinaikkan oleh paket ini.

## 2. Perbandingan sumber harga independen (B19, lintas sumber)

**Pemeriksaan ulang hari ini.** Proxy sesi cloud ini hanya mengizinkan `dukascopy.com` dan `xm.com` di antara
penyedia harga. Pengambilan lewat agen web untuk `lbma.org.uk`, `cmegroup.com`, `developer.oanda.com`, `histdata.com`,
`truefx.com` dan `wiki.dukascopy.com` gagal di DNS. Dua halaman Dukascopy terbaca dan ringkasannya ada di tabel.
Fakta lain berasal dari laporan repo bertanggal yang ditautkan, bukan dari pemeriksaan ulang hari ini.

| Sumber | Coverage 2020–2026 | Resolusi | Sisi | Zona/DST | Format/metode | Biaya | Lisensi | Butuh owner | Beda antarbroker |
|---|---|---|---|---|---|---|---|---|---|
| **Dukascopy JForex IHistory** | Diklaim penuh. Belum diobservasi | tick, bar per sisi | bid **dan** ask terpisah | epoch ms UTC | Java SDK, akun demo. Exporter repo `scripts/JForexHistoryExport.java` siap | Demo gratis (perlu akun) | Ketentuan akun. Hak simpan/audit belum dikonfirmasi tertulis | **Ya**: akun demo dan run native | Feed SWFX Dukascopy, bukan XM. Selisih harga dan spread harus diukur, bukan diasumsikan |
| Dukascopy S3 BI5 | Prefix XAU belum dibuktikan | tick | ask/bid integer | ms dari awal hari UTC | BI5 harian, Requester Pays | Biaya AWS kecil, **berbayar** | Belum diperiksa | Ya: akun AWS dan persetujuan biaya | Sama dengan JForex, jadi bukan sumber kedua yang independen terhadap JForex |
| Dukascopy Trading Breaks (terbaca 14 Des) | Kalender sesi, bukan harga | — | — | "special trading hours schedule in GMT", "not guaranteed and may be subject to change" | Halaman web | Gratis | — | Tidak | Berguna untuk mengklasifikasi celah, bukan untuk OHLC |
| HistData | Katalog 2009–Nov 2026. Observasi Nov 2026 berhenti 13 Nov, 749 konflik M1 | M1 bid, tick bid/ask | M1 BID | EST tetap tanpa DST (UTC−5) | ZIP per bulan lewat form | Gratis (FTP berbayar) | UNRESOLVED ([laporan](PHASE_02B_HISTDATA_LICENSE_REPORT.md)) | Klarifikasi tertulis | Upstream anonim |
| OANDA v20 | Diklaim. Kontrol HTTP 401 | M1 | B/A/M terpisah | UTC (RFC3339) | REST, akun | Akun (demo/live) | Ketentuan akun | Ya: akun dan token | Feed OANDA |
| FXCM ForexConnect | M1 sejak 2009 menurut katalog | M1 | bid/ask | UTC | API, akun | Akun | Belum diperiksa | Ya | Feed FXCM |
| Sepaul (GitHub) | M1 2021-01-03 sampai 2026-10-01 | M1 | BID | Belum terverifikasi | Repo publik | Gratis | CC BY 4.0, rantai hak broker NOT VERIFIED | Tidak untuk akses, ya untuk hak | Broker anonim. Hanya diagnostik |
| LBMA Gold Price (IBA) | Penuh | 2× sehari (lelang AM/PM London) | Harga lelang | London | Lisensi data IBA | Berbayar untuk historis/redistribusi | Lisensi IBA | Ya | Benchmark, **bukan intraday**. Tidak bisa memverifikasi candle M15 |
| CME COMEX GC (DataMine) | Penuh | tick/top-of-book | bid/ask/trade | CT | DataMine, berbayar | **Berbayar** | Lisensi CME | Ya | Instrumen berbeda (futures, basis vs spot). Hanya korroborasi peristiwa, bukan OHLC spot |

Sumber: [matriks penyedia 02B-ALT](PHASE_02B_ALT_PROVIDER_MATRIX.md), [Dukascopy](PHASE_02B_ALT_DUKASCOPY_REPORT.md),
[HDR final](PHASE_02B_HDR_FINAL_DECISION.md), [ALT2](PHASE_02B_ALT2_RECOMMENDATION_REPORT.md),
[hak pakai ALT2Q](PHASE_02B_ALT2Q_LICENSE_REPORT.md). Baris LBMA dan CME berasal dari pengetahuan umum tentang
produk tersebut dan **belum diverifikasi pada halaman resmi** dalam sesi ini. Keduanya dicantumkan hanya untuk
menjelaskan kenapa keduanya tidak cocok sebagai pembanding M15.

**Rekomendasi pembanding B19 dan lintas sumber:** Dukascopy JForex dengan akun demo (gratis, bid dan ask terpisah,
timestamp UTC ms, exporter sudah ada di repo). Dukascopy bukan broker owner, jadi selisih level harga dan spread
adalah hasil yang diharapkan, bukan kesalahan. Yang diuji adalah apakah **peristiwa** (waktu UTC, arah, besaran range)
konsisten. Sumber ketiga (OANDA atau FXCM) dibutuhkan bila Dukascopy dan XM tidak sepakat.

## 3. Bukti dan referensi resmi

| Klaim | Bukti | Status hari ini |
|---|---|---|
| Rilis CPI 13 Des 2022 dan Employment Situation 2 Des 2022 pukul 08:30 ET | [CPI](https://www.bls.gov/news.release/archives/cpi_12132022.htm), [Empsit](https://www.bls.gov/news.release/archives/empsit_12022022.htm) via [Q10](XAUUSD_Q10_PHASE04_READINESS.md) | Tercatat 11 Des (HTTP 200). Host ditolak proxy 14 Des, tidak dicek ulang |
| Pernyataan FOMC 14 Des 2022 14:00 | [Fed](https://www.federalreserve.gov/newsevents/pressreleases/monetary20221214a.htm) via Q10 | Sama |
| Jadwal FOMC, BLS, BEA, Census, DOL sebagai otoritas | URL di [`configs/historical_calendar_sources.json`](../configs/historical_calendar_sources.json) | Kandidat, belum ada sensus |
| Dukascopy: jadwal break dalam GMT dan tanpa jaminan | [Trading breaks](https://www.dukascopy.com/swiss/english/marketwatch/trading-breaks-calendar/) | Terbaca 14 Des |
| Dukascopy: pembukaan sistem dan settlement harian 22:00 GMT setelah DST AS berakhir (berita 30.10.2026) | Beranda dukascopy.com | Terbaca 14 Des. Mendukung jadwal sesi berbasis New York di `bar.dalam_sesi` |
| Ekspor owner: tiga SHA, encoding, baris | [R2 §5](XAUUSD_NATIVE_EXECUTION_20261212_R2.md), [hash_format](owner_evidence_20261212_r2/data/hash_format_20261212.txt) | Laporan owner, tidak di-hash ulang |
| Keputusan D-TZ dan screenshot B19 | [Sesi malam §6–7](XAUUSD_OWNER_EXECUTION_20261212_MALAM.md) | Laporan owner |

## 4. Kelayakan sumber berita (B3)

**Status: NOT QUALIFIED.** Hari ini tidak ada sumber kalender yang bisa diambil dari sesi cloud ini karena host
federalreserve.gov, bls.gov, bea.gov dan dol.gov ditolak proxy. Tidak ada data kalender yang diakuisisi.

Rencana normalisasi sudah diimplementasikan dan dikunci tes di `xauusd/kualifikasi/kalender.py`:

| Elemen | Implementasi |
|---|---|
| Event identifier | `event_id` + `versi`. Pasangan ganda dikarantina |
| Event type | `keluarga` harus salah satu dari 8 keluarga §7 (FOMC, CPI, NFP, FED_CHAIR, PPI, RETAIL_SALES, PCE, JOBLESS_CLAIMS) |
| Scheduled timestamp | `terjadwal_lokal` kanonik tanpa offset + `zona_lokal` wajib. Jam DST ambigu atau tidak ada ditolak |
| Actual release | `rilis_aktual_utc`. Status RILIS tanpa jam aktual dikarantina |
| UTC | Dihitung dari jam lokal dan zona (zoneinfo). `terjadwal_utc` dari sumber harus cocok, jika tidak dikarantina |
| Timezone | IANA. Timestamp tanpa label tidak pernah ditebak |
| Provenance | `sumber_url`, `sumber_sha256` (64 hex), `diambil_utc` wajib |
| Revisi | Versi baru dengan `known_at_utc`. Keputusan pada waktu t hanya memakai versi dengan known_at ≤ t |
| Missing data | Sel keluarga×bulan tanpa sensus otoritas = **UNKNOWN**. Jumlah yang tidak cocok = TIDAK_COCOK. Event masa lalu tanpa jam rilis aktual = BELUM_TERVERIFIKASI |

Blackout memakai tiga status: `BLACKOUT`, `CLEAR`, dan `UNKNOWN`, ditambah `KETATKAN_SL` untuk Jobless Claims sesuai §7.
`CLEAR` hanya keluar bila **semua** keluarga wajib LENGKAP untuk bulan t dan bulan tetangga dalam ±2 jam. Tes
memastikan UNKNOWN tidak pernah berubah jadi CLEAR. Jendela 15/15 dan FOMC 30/60 inklusif di kedua batas.
Rilis yang terlambat memperpanjang blackout sampai rilis aktual + jendela sesudah. Rilis yang dibatalkan tidak
dihitung dan tidak memblokir.

**Apakah rencana ini bisa memenuhi §7?** Untuk tujuh keluarga terjadwal (FOMC, CPI, NFP, PPI, Retail Sales, PCE,
Claims), bisa, asal ada arsip jadwal resmi. **FED_CHAIR adalah titik lemah.** Pidato sering diumumkan mendadak dan
waktu kapan jadwalnya diketahui (known-at) jarang terarsip. Tanpa bukti itu, sel FED_CHAIR akan UNKNOWN dan seluruh
bulan tidak bisa CLEAR. Owner perlu memutuskan secara tertulis apakah definisi keluarga ini dipersempit (misalnya
hanya testimoni kongres dan konferensi pers terjadwal) atau periode itu tetap UNKNOWN. Alat ini tidak memutuskan
hal itu dan tidak melonggarkan §7.

Kasus khusus yang wajib ada di sensus: aksi FOMC tak terjadwal pada Maret 2020, dan pergeseran atau pembatalan
rilis BLS saat shutdown 2025. Untuk shutdown 2025, pengumuman resmi BLS belum diverifikasi dalam sesi ini.

## 5. Hasil tes

> Rekonsiliasi #94 (v1.60) dengan #93 di `b078f8e`. Linux Python 3.12, 63 tes kualifikasi sintetis dan 29 tes Cloud 4 serta pengaman B7 lulus. Empat tes API dashboard yang sebelumnya gagal lulus setelah build. Suite penuh tidak diulang. Review independen Q25 tetap terbuka.

Lokal (Linux, Python 3.13.18, pytest 9.1.1). Semua tes memakai fixture sintetis, tanpa data owner.

| Berkas | Lulus | Cakupan |
|---|---:|---|
| `tests/test_kualifikasi_bar.py` | 18 | Agregasi OHLC M5/M15, missing interval, candle PARSIAL dan TERPOTONG, bucket kosong tidak direka, duplikat, urutan mundur, OHLC rusak, bid/ask (ask < bid, ask tidak lengkap), jeda harian NY lintas DST AS, bar di jeda/akhir pekan, jam DST server tidak ada/ambigu (Athens dan NY+7), zona wajib, header/BOM, minggu beda-DST Athens vs NY+7, provenance, hash kanonik, CLI exit code |
| `tests/test_kualifikasi_pisah.py` | 22 | Berhenti tepat di batas UTC, baris sesudah batas tidak di-parse (baris rusak sesudah batas tidak memicu error), BOM/CRLF dipertahankan, sumber tidak berubah, keluaran identik bila sumber seluruhnya di jendela, manifest reproducible, tanpa overwrite, 10 kasus metadata ambigu atau salah tanpa sisa keluaran, kunci JSON ganda, mandat data asli, mandat sintetis pada berkas asli, DST ambigu, urutan mundur, keluaran di dalam repo, partisi validasi butuh persetujuan terpisah dan tidak pernah melewati 2025-01-01 |
| `tests/test_kualifikasi_kalender.py` | 18 | Konversi ET→UTC lintas DST, 15/15, FOMC 30/60, Claims, UNKNOWN≠CLEAR, sensus tidak cocok, tepi bulan, point-in-time reschedule, rilis terlambat, belum terverifikasi, dibatalkan, 6 record rusak dikarantina, 83 bulan |
| `tests/test_kualifikasi_kesiapan.py` | 5 | Checklist repo sah dan BLOCKED, VERIFIED tanpa bukti ditolak, status tak dikenal dan ID ganda, dokumen BLOCKED tidak bisa dilonggarkan, sumber kalender NOT_QUALIFIED |
| **Total baru** | **63** | |

### 5a. Suite lengkap dan paritas

Kandidat `9d39243` di Linux, setelah `pip install -r requirements-data.txt -r requirements-realtime.txt`:
`python3 -m pytest tests/ -q` → **2251 lulus, 4 gagal, 5 dilewati, 4 xfail** (18 menit). Keempat kegagalan
(`test_dashboard_api_opt_in_and_execution_isolation` ×3, `test_batch_db_cannot_feed_dashboard_or_execution_api`)
**juga gagal di main `5644a43`** dengan sebab yang sama: `web/quantlab/dist` tidak ada karena dashboard belum
di-build di container. Workflow `pages.yml` mem-build dashboard lebih dulu. Kegagalan ini tidak terkait paket ini.
`node web/tests/parity.mjs`: paritas JS ↔ Python cocok, 9 kasus, 420 trade (engine tidak disentuh).
`scripts/check_dataset_commit.py` dan `scripts/check_secrets_tracked.py` lulus.

Satu temuan saat menulis tes: ekspektasi awal saya untuk konversi `NY+7`
00:00 server salah (UTC 04:00). Alat benar (21:00 UTC, 17:00 New York EDT), dan tes diperbaiki.

## 6. Prosedur verifikasi B19 oleh kustodian

**B19-2021 (bar 2021-08-09 01:45 server, development).** Boleh dikerjakan tanpa mandat holdout. Tetap tidak boleh
mengubah atau menghapus candle.

1. **Pin waktu.** 01:45 server, Agustus, di bawah Athens dan NY+7 sama-sama UTC+3. Jadi bar M15 = `[2021-08-08 22:45, 23:00) UTC`.
   Jendela banding: `[22:15, 23:30) UTC` (bar target ± dua bar tetangga).
2. **Sumber pertama (XM, sudah ada).** Dari `a5d935ee…` (M1, development), ambil 15 bar M1 `[22:45, 23:00) UTC` dan
   agregasikan: `python -m xauusd.kualifikasi periksa-m1 --data <potongan M1 jendela> --zona Europe/Athens --mulai 2021-08-08T22:15Z --akhir 2021-08-08T23:30Z`.
   Cocokkan OHLC M15 hasil agregasi dengan bar `335d2db9…` dan screenshot (O 1753,56 H 1753,56 L 1680,44 C 1680,44).
   Catat bila M15 tidak sama dengan agregasi M1 dari broker yang sama. Itu temuan D-02 tersendiri.
3. **Sumber kedua (independen).** Akun demo Dukascopy, exporter JForex di repo, instrumen XAU/USD, tick bid dan ask,
   `[2021-08-08 22:00, 2021-08-09 00:00) UTC`. Simpan berkas mentah privat dan catat SHA-256, versi SDK, akun (tanpa
   nomor), waktu ekspor UTC.
4. **Bandingkan dengan aturan yang dibekukan sebelum melihat angka.** Bandingkan menit pertama turun di bawah 1700,
   low BID per menit, range M15, dan menit pemulihan. Toleransi diusulkan: waktu ±1 menit, low ±USD 5, range ±15%.
   Owner menetapkan toleransi sebelum langkah 3.
5. **Disposisi tertulis kustodian.** Pilih KONSISTEN (bar dipertahankan, B19-2021 jadi REPORTED, lalu VERIFIED sesudah
   review independen), BERBEDA (bar dipertahankan, ditandai, dan dibahas sebagai risiko data sebelum L5), atau
   TIDAK DAPAT DIBANDINGKAN (tetap PENDING). Jangan menyunting bar.
6. **Bukti ke repo.** Hanya SHA, parameter, dan disposisi. Tanpa harga mentah dan tanpa nomor akun.

**B19-2026 (bar 2026-01-29 17:15 server, holdout).** Langkah 1–6 identik, hanya dengan **mandat kustodian khusus**
yang menyebut bar, jendela ±2 bar, sumber, siapa yang melihat, dan larangan memakai hasilnya untuk evaluasi. Untuk
Januari, Athens (EET UTC+2) dan NY+7 (EST+7 = UTC+2) juga sama, sehingga 17:15 server = 15:15 UTC. Ini dihitung dari
aturan zona, bukan dari data. Tanpa mandat, bar ini tidak diperiksa. Paket ini tidak memeriksanya.

Berita volatilitas emas pada tanggal-tanggal itu bukan bukti OHLC dan tidak dipakai untuk menutup B19 (lihat v1.49).

## 7. Runbook pemisahan fisik (Claude Laptop, setelah otorisasi)

Alat: `python -m xauusd.kualifikasi pisah`. Pre-check menolak sebelum membuka berkas bila: mandat kurang field,
kunci JSON ganda, tujuan bukan development/validation, tindakan `hash_sumber` + `pisah_<tujuan>` tidak ada, jendela
di luar partisi, mandat kedaluwarsa, zona argumen ≠ zona mandat, encoding ≠ mandat, keluaran sudah ada atau ada di
dalam checkout Git. Untuk data asli dibutuhkan juga `--mandat-asli`, `tanda_tangan_ref`, dan reviewer yang bukan
pemberi mandat. Validasi butuh `persetujuan_validasi_ref`.

1. **Mandat owner** (di luar repo, misalnya `%USERPROFILE%\xauusd_custody\mandat_D01.json`):
   ```json
   {"mandat_id": "D01-VAL-2023-2024", "tujuan": "validation",
    "sumber_sha256": "df7bcb698fe7464d7c1d11476380ec19b12de68aa254571c52dc11673d77a022",
    "zona": "<keputusan D-TZ owner untuk SHA ini>", "encoding": "UTF-8",
    "timeframe_menit": 15, "jendela_utc": {"mulai": "2023-01-01T00:00:00Z", "akhir": "2025-01-01T00:00:00Z"},
    "kedaluwarsa_utc": "<maks 7 hari>", "tindakan": ["hash_sumber", "pisah_validation"],
    "sintetis": false, "diberikan_oleh": "owner", "reviewer": "<sesi/pihak lain>",
    "tanda_tangan_ref": "<komentar PR/issue owner>", "persetujuan_validasi_ref": "<izin akses validasi>"}
   ```
   Catatan: `XAUUSD_M15.csv` dilaporkan ASCII, dan alat mendeteksinya sebagai `UTF-8`. Zona 2023+ masih PENDING,
   jadi **D-01 tidak bisa jalan sebelum keputusan D-TZ 2023+**. Alat tidak memakai default.
2. **Persiapan.** Checkout bersih pada SHA yang di-review. Jalankan `python -m pytest tests/test_kualifikasi_pisah.py -q`
   di laptop dan harus 22 lulus. Jika berkas sumber belum read-only, ubah atribut sumber jadi read-only.
3. **Eksekusi** (folder keluaran baru, di luar repo dan di luar folder sumber):
   ```bash
   python -m xauusd.kualifikasi pisah --sumber "$SRC" --mandat "$MANDAT" --keluar "$OUT_DIR" --zona "$ZONA" --mandat-asli
   ```
   Exit 2 berarti ditolak, tidak ada keluaran, sumber tidak tersentuh. Salin baris `DITOLAK …` ke laporan.
   Jangan menjalankan ulang dengan argumen yang dilonggarkan.
4. **Yang dibaca alat.** Seluruh byte sumber dibaca dua kali untuk SHA sebelum dan sesudah (tindakan `hash_sumber`).
   Parser berhenti pada bar pertama yang selesai sesudah `jendela.akhir`. Kolom harga sesudahnya tidak di-parse dan
   tidak ditulis. Buffer baca (maksimal puluhan KiB) di-decode di memori. Ini dicatat di manifest (`catatan_paparan`).
   Bila owner menilai pembacaan byte holdout untuk hash pun tidak diizinkan, mandat harus menyatakannya, dan jalan
   satu-satunya adalah **ekspor ulang dari terminal MT5 dengan rentang 2023-01-01..2024-12-31** (lebih bersih
   daripada memecah berkas).
5. **Hasil.** `<mandat_id>.validation.csv` (read-only, byte baris asli) dan `manifest.json` (SHA sumber, SHA
   keluaran, jumlah bar, bar pertama/terakhir UTC, alasan berhenti, digest mandat, versi tzdata, git SHA alat).
   Pastikan `bar_terakhir_utc` + 15 menit ≤ `2025-01-01T00:00:00Z`.
6. **Review independen** atas manifest (bukan data). Commit hanya manifest tersanitasi ke
   `reports/owner_evidence_<tanggal>/`. Berkas sumber campuran tetap tersegel di tempatnya. Alat ini tidak pernah
   memindah atau menghapus sumber.
7. **Untuk L5**, berkas development sudah terpisah. Pemisah bisa dipakai dalam mode verifikasi (`tujuan: development`,
   jendela 2020–2023). Hasil yang diharapkan: `berhenti: EOF` dan `identik_dengan_sumber: true`, yang membuktikan
   berkas tidak memuat bar ≥ 2023.

## 8. Tugas owner yang konkret

| # | Tugas | Membuka |
|---|---|---|
| O1 | Keputusan D-TZ tertulis untuk `335d2db9…` (M15 2020–2022). Jalankan dulu `cekdata` tanpa dan dengan `--source-tz` pada berkas itu | B18-M15, L5 |
| O2 | Izin tertulis L5 dengan SHA, zona, jendela 2020–2022 | L5 (diagnostik saja) |
| O3 | Buat akun demo Dukascopy, lalu jalankan exporter JForex untuk `[2021-08-08 22:00, 2021-08-09 00:00) UTC` (tick bid/ask). Tetapkan toleransi §6.4 sebelum melihat data | B19-2021, lintas sumber |
| O4 | Disposisi kustodian B19-2021 sesudah O3 | B19-2021 |
| O5 | Putuskan apakah B19-2026 diverifikasi, dan bila ya, terbitkan mandat kustodian berbatas | B19-2026 |
| O6 | Putuskan jalur D-01: ekspor ulang MT5 2023–2024 (disarankan) atau pemisahan dengan mandat §7. Keduanya butuh D-TZ 2023+ | D-01 |
| O7 | Pilih sumber kalender: sensus resmi (gratis, butuh tenaga) atau minta penawaran tertulis Trading Economics (berbayar, butuh persetujuan). Putuskan definisi FED_CHAIR | B3 |
| O8 | Izinkan host resmi (federalreserve.gov, bls.gov, bea.gov, census.gov, dol.gov) di jaringan sesi cloud, atau jalankan pengumpulan sensus dari laptop | B3 |
| O9 | Hak simpan/audit tertulis untuk sumber yang dipilih (Dukascopy/HistData/vendor kalender) | Provenance, B2, B3 |
| O10 | Tunjuk reviewer independen untuk alat `xauusd/kualifikasi` (penulis ≠ reviewer) | Semua alat paket ini |

## 9. Critical path menuju backtest diagnostik (L5)

L5 adalah diagnostik 2020–2022, bukan Phase 04. Jalur terpendek:

1. Review independen PR ini (O10). Paralel dengan langkah 2.
2. O1, D-TZ M15 `335d2db9…`.
3. Verifikasi berkas development dengan `pisah` mode verifikasi (§7.7) dan `cekdata` otomatis dan eksplisit pada SHA yang sama.
4. Kebijakan B19: owner memutuskan apakah L5 menunggu B19-2021 (O3–O4) atau berjalan dengan bar itu ditandai.
   Prosedur Q10 meminta keputusan ini tertulis.
5. O2, izin tertulis L5.
6. Jalankan `xauusd.diagnostik` sesuai Q10 dengan catatan "tanpa blackout berita" (B3 NOT QUALIFIED).

Phase 04 butuh lebih banyak hal lagi: B2 atau keputusan basis data candle, M5, B3 QUALIFIED, D-01, D-02,
provenance, lintas sumber, B17, B5 dan re-freeze. Jalur terpanjangnya adalah **B3** (sensus 83 bulan × 8 keluarga)
dan **B2** (belum ada penyedia yang qualified).

## 10. Yang tidak bisa diselesaikan dari cloud

- Membaca halaman resmi Fed, BLS, BEA, Census, DOL, LBMA, CME, OANDA, HistData. Proxy menolak host tersebut pada 14 Des.
- Mengakses data owner (tiga SHA), menjalankan `cekdata` atau `diagnostik` padanya, dan memverifikasi hash.
- Membuat akun atau mengekspor data Dukascopy, OANDA atau FXCM.
- Memutuskan D-TZ, izin L5, mandat kustodian, toleransi B19, definisi FED_CHAIR, dan pembelian vendor.
- Review independen atas alat paket ini. Penulis tidak boleh me-review dirinya sendiri.
- ACL filesystem native dan pemisahan mount di Windows. Alat hanya menolak keluaran di dalam checkout dan tidak
  menulis ke sumber.

Rujukan: [log master](../XAUUSD_MASTER_PROJECT_LOG.md) · [blocker matrix](XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) ·
[Cloud 4](XAUUSD_CLOUD4_DATA_20261212.md) · [Q10](XAUUSD_Q10_PHASE04_READINESS.md) ·
[rekomendasi kalender](XAUUSD_HISTORICAL_NEWS_CALENDAR_RECOMMENDATION.md).

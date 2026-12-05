# Phase 02B-INT — Audit QA independen integrasi data

Audit ini menguji kandidat integrasi data historis secara independen. Isinya hanya
artefak audit dan tes adversarial. Audit tidak mengubah kode kandidat, engine yang
disetujui, atau registry strategi. Tidak ada data historis sungguhan yang diunduh.
Tidak ada klaim profitabilitas.

## 1. Referensi dan silsilah commit

| Referensi | SHA | Hasil verifikasi |
|---|---|---|
| Kandidat integrasi (`codex/phase-02b-int-readiness`) | `3cc61372ad2097982098efc49cc8e47183faa08c` | Ujung branch remote sama persis dengan SHA ini |
| Parent langsung yang diharapkan | `9fa72eeb5464c85686dca3eea85b891381360189` | Parent tunggal kandidat (`git log --format=%P`) |
| Baseline implementasi upstream | `435023090abda275938d0d1e59dbe5491943dcb4` | Ancestor kandidat. Jaraknya 2 commit (`9fa72ee`, `3cc6137`), jadi baseline **bukan** parent langsung, sesuai pernyataan |
| Engine yang disetujui | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` | Ancestor kandidat, berjarak 21 commit |
| Branch audit | `claude/phase-02b-int-iqa-r7c4y0` | Dibuat langsung dari kandidat. Branch hanya berisi commit audit ini |

**Branch INT-SCALE dan INT-CAL tidak ada.** Pencarian `git ls-remote --heads origin`
untuk pola `int`, `scale`, dan `cal` hanya menemukan `codex/phase-02b-int-readiness`
dan beberapa branch lama yang tidak relevan. Akibatnya, **skalabilitas volume penuh
dan kompatibilitas kalender otoritatif berstatus NOT VERIFIED.** Tidak ada branch
yang digabung.

**Engine tetap utuh.** `git diff 355673b..3cc6137 -- xauusd web` hanya menyentuh
`xauusd/data_pipeline/` (17 berkas baru). Di luar folder itu, `xauusd/` dan `web/`
identik byte per byte dengan engine yang disetujui. Dari baseline `4350230` ke
kandidat, `xauusd/` dan `web/` tidak berubah sama sekali.

## 2. Bukti pengujian

Runtime yang dipakai adalah Python 3.12.3 (venv dengan `requirements-data.txt` yang
dipin, ditambah `jsonschema` khusus untuk validasi skema) dan Node 22.23.5.
Laporan kandidat memakai Python 3.12.14 dan Node 24.22.3.

| Perintah | Hasil |
|---|---|
| `python -m pytest -q -rx tests/phase02b_int_iqa` (suite independen ini) | **153 passed, 3 xfailed** (cacat terkonfirmasi, strict) |
| `python -m pytest -q tests/phase02b_int` (suite kandidat) | 30 passed |
| `python -m pytest -q --ignore=tests/phase02b_int --ignore=tests/phase02b_int_iqa tests scripts/test_phase_02b_{alt2,ev_r2,hdr,hdr2,hdr2_r1}.py` | 250 passed |
| `node web/tests/parity.mjs` | 48 + 14 + 2 + 4 kasus, paritas 9 kasus / 420 trade / 30.000 bar cocok |
| `python web/tests/make_fixture.py` lalu `git diff --quiet web/tests` | Fixture diregenerasi byte-identik |
| `python scripts/check_dataset_commit.py`, `bash web/build.sh` | Lulus |
| `python tests/phase02b_int_iqa/bench_scale.py 50000 200000 500000 1000000` | Lihat §7 |

Tes ditandai `xfail(strict=True)` bila perilaku benarnya jelas tetapi kandidat
belum memenuhinya. Kalau cacatnya diperbaiki, tes itu menjadi XPASS dan gagal,
sehingga penandanya harus dicabut. Tes bernama `test_limitation_*` hanya
mengkarakterisasi perilaku saat ini. Lolosnya tes semacam itu **bukan**
pernyataan bahwa perilakunya benar.

### Suite adversarial independen (`tests/phase02b_int_iqa/`)

| Berkas | Isi |
|---|---|
| `_reference.py` | Agregator referensi yang ditulis dari prinsip pertama dengan iterasi grid UTC. Modul ini tidak mengimpor `tools.phase02b_int` maupun `xauusd.data_pipeline.aggregate`. Generator tick dan M1 acak ber-seed menyisipkan tick tepat di `end-1ms` dan `end` setiap menit, membuat celah acak, dan melintasi tengah malam UTC. |
| `test_iqa_aggregation.py` | 48 kasus acak (8 seed × 3 frame × tick/M1) dengan `start`/`as_of` tak sejajar. Jalur tick→M15 dibandingkan dengan tick→M1→M15. Prefix invariance diuji di **setiap** cutoff menit, termasuk −1 ms. Juga diuji: baris masa depan yang diracun, bar M1 yang belum close, interval awal yang tak lengkap, larangan pengisian sintetis, dan frame yang tidak didukung. |
| `test_iqa_adapters.py` | HistData: EST tetap di musim dingin/panas, jam NY yang tak eksis atau ambigu, placeholder volume. BI5: format LZMA-alone, 20.000 record yang melintasi batas chunk baca, data terpotong, offset di luar jam, urutan terbalik, quote bersilang, partisi kosong, divisor salah. XM: header dipermutasi, kolom spread diabaikan, jam tak konsisten, offset epoch, tick ber-quote nol, perpindahan DST server. JForex: kebijakan milidetik sama, spread nol, presisi. MDL: kebingungan detik vs ms. Sepaul: layout arsip. CSV berpasangan: ask kosong sebagian atau campuran, bersilang. Normalisasi dan penolakan stempel waktu. Validasi receipt. |
| `test_iqa_calendar_gaps.py` | Akhir pekan, libur, maintenance harian, dan pembukaan sesi. Invariansi grid UTC terhadap DST AS dan UE. Menit hilang tidak di-carry-forward. Jembatan engine menolak jendela bercelah. |
| `test_iqa_publication.py` | Fingerprint tidak bergantung pada path atau urutan input, tetapi berubah bila satu byte input berubah, dan terikat runtime. 6 publisher paralel (spawn) konvergen ke satu versi. Proses yang crash sebelum `rename` meninggalkan `.partial-*` lalu dipulihkan. Tampering ditolak tanpa perbaikan diam-diam. Pemalsuan dataset karantina diuji. Gerbang kualifikasi diuji. Partisi tumpang-tindih, bersentuhan, bersarang, dan CRLF diuji. Batas jendela diuji. |
| `test_iqa_reconcile_schema.py` | Rekonsiliasi dibandingkan dengan ekspektasi independen: missing, conflict, coverage, selisih harga, outlier, korelasi yang tak terdefinisi, carry-forward. Rekonsiliasi atas JSONL terbitan. Validasi Draft 2020-12 atas **semua** keluaran (tick, M1, M1 berpasangan), manifest, receipt, dan evidence kualifikasi, plus mutasi negatif. |
| `test_iqa_engine_parity.py` + `js_backtest.mjs` | 45 hari M1 sintetis kontinu, dipublikasikan ke karantina, lalu `engine_csv` M15 dan M1. Nilai CSV dicocokkan dengan bar JSONL, dan M1 yang di-resample dicocokkan dengan M15. Stempel waktu dan OHLC yang di-parse Python dan JS identik. Trade engine Python dan JS identik untuk 3 strategi × 2 konfigurasi (24 trade). |
| `bench_scale.py` | Pengukuran waktu dan RSS puncak. Berkas ini bukan tes. |

## 3. Temuan

| ID | Keparahan | Area | Temuan | Bukti |
|---|---|---|---|---|
| IQA-F04 | **Tinggi** (untuk ingestion XM) | Adapter / DST | `epoch_offset_ms` XM bernilai konstan per berkas, dan tidak ada deteksi perpindahan DST server di dalam satu berkas. Ekspor kontinu yang melintasi EET→EEST tetap diterima, tetapi menghasilkan celah palsu 1 jam, dan setiap bar sesudahnya bergeser +1 jam. Kondisi ini tidak memicu error. Satu-satunya pengaman adalah disiplin penulis receipt. | `test_limitation_xm_fixed_offset_cannot_span_server_dst` |
| IQA-F11 | **Tinggi** (untuk volume penuh) | Skalabilitas | Seluruh proses berjalan di memori dalam satu publikasi, tanpa eksekusi berpartisi. Pemakaian sekitar 1,6 KiB RSS dan 40 µs per tick. Keluaran sekitar 14× ukuran input karena `constituents` mengulang setiap tick di M1, M5, dan M15. | §7 |
| IQA-F10 | Sedang | Kalender | Lapisan INT tidak memakai kalender (`calendar: "unverified"`). Akhir pekan, libur, dan maintenance tidak bisa dibedakan dari outage. Bar pembukaan sesi yang dimulai di tengah interval ditandai `is_complete=false`, sama seperti data hilang. `Calendar` dari `data_pipeline` tidak tersambung. Jembatan engine menolak celah apa pun, sehingga serah-terima multi-sesi ke engine mustahil. | `test_iqa_calendar_gaps.py` |
| IQA-F01 | Sedang | Rekonsiliasi | `reconcile()` crash dengan `TypeError: str - str` bila diberi bar dari JSONL terbitan, karena harga tersimpan sebagai string desimal. Rekonsiliasi lintas-provider hanya bisa dilakukan atas bar di memori, dan tidak tersedia decoder untuk keluaran terbitan. | `test_reconcile_published_jsonl` (xfail strict) |
| IQA-F03 | Sedang | Adapter BI5 | Partisi BI5 nol byte memunculkan `EOFError`, bukan partisi kosong atau `ValueError`. Satu receipt untuk jam tanpa tick menggagalkan seluruh build dengan exception tak terkendali. Hasilnya tetap fail-closed, tetapi kasus operasional yang lazim tidak tertangani. | `test_bi5_empty_partition_is_handled` (xfail strict) |
| IQA-F06 | Sedang | Adapter | Tidak ada pita kewajaran harga per instrumen. Divisor BI5 yang salah (10 alih-alih 1000) diterima dan menghasilkan bid 202010. Kesalahan skala hanya tertangkap bila kebetulan melanggar presisi. | `test_limitation_bi5_divisor_has_no_price_plausibility_band` |
| IQA-F02 | Rendah | Adapter XM/Sepaul | `real_volume` bernilai `"0"` menjadi `null`, sedangkan `"0.0"` menjadi `0.0`. Placeholder nol diperlakukan tidak konsisten. | `test_xm_zero_real_volume_placeholder_consistent` (xfail strict) |
| IQA-F05 | Rendah / info | Fingerprint | Versi dataset memuat versi Python dan tzdata. Data identik yang diproses di 3.12.3 dan 3.12.14 menghasilkan versi berbeda, walau checksum keluarannya sama. Reproduksi lintas mesin menuntut runtime yang persis sama. | `test_limitation_fingerprint_is_runtime_bound` |
| IQA-F07 | Rendah / info | Publikasi | Dataset karantina hanya dijaga oleh konsistensi internalnya. Dataset yang diubah, lalu checksum dan versinya dihitung ulang dan direktorinya diganti nama, tetap lolos `verify()`. Pemalsuan ini baru tertangkap bila konsumen mem-pin `expected_version`. `engine_csv` tidak mewajibkan pin. Jalur produksi aman karena evidence terikat pada `dataset_content_sha256` dan digest tepercaya. | `test_limitation_quarantine_integrity_is_self_consistency_only` |
| IQA-F08 | Rendah | Parsing | `int()` menerima garis bawah (`1_704_067_200_000`) dan `Decimal` menerima eksponen (`2.02e3`). Stempel MDL dalam detik yang kebetulan kelipatan 60.000 dibaca sebagai milidetik tahun 1970. Filter jendela di `build()` memitigasi kasus terakhir. | `test_limitation_integer_parsing_is_lenient`, `test_mdl_epoch_ms_and_seconds_confusion` |
| IQA-F09 | Rendah | Kontrak | Pola desimal di skema menerima harga negatif atau nol, karena hanya runtime yang menolaknya. Tes kandidat tidak pernah memvalidasi keluaran terhadap skema, dan `jsonschema` tidak dipin di requirements. Semua keluaran nyata **lolos** skema. | `test_limitation_schema_permits_negative_prices`, `test_published_outputs_conform_to_schemas` |
| IQA-I1 | Info | Adapter | Tick yang identik pada milidetik sama dibuang sebagai duplikat bila `ordered_same_ms_ticks=false`, sehingga `tick_count` turun. Tick berbeda pada milidetik sama menggagalkan berkas. Kebijakan ini bergantung pada provider dan butuh evidence. | `test_jforex_same_millisecond_policy` |
| IQA-I2 | Info | DST lokal | Wall-clock ambigu (fall-back) menolak **seluruh** berkas. Sikap ini konservatif, tetapi sumber lokal yang melintasi fall-back harus dipecah atau diekspor ulang dalam UTC. | `test_timestamp_rejections` |
| IQA-I3 | Info | Adapter | Tick XM dengan bid/ask 0 menggagalkan seluruh berkas. Member M5–H1 di arsip Sepaul tidak diperiksa silang terhadap M1. | `test_xm_zero_quote_tick_fails_whole_file`, `test_sepaul_layout_and_unverified_higher_frames` |

Tidak ditemukan lookahead atau kebocoran data masa depan. Tidak ditemukan selisih
antara agregator dan referensi independen. Tidak ditemukan publikasi parsial yang
terlihat oleh pembaca. Tidak ditemukan perubahan perilaku engine.

## 4. Matriks kompatibilitas kontrak data

`✔` = diverifikasi oleh tes · `—` = tidak berlaku · `✖` = tidak kompatibel · `◐` = bersyarat

| Field / kontrak | Tick (JForex, BI5, HistData-T, XM-T) | M1 bid (XM, HistData, Sepaul, MDL, m1-csv) | M1 berpasangan | Skema JSON | `engine_csv` → Python `load_csv` | `engine_csv` → JS `parseCsv` | `reconcile()` |
|---|---|---|---|---|---|---|---|
| `timestamp_utc` / `bar_start_utc` (UTC, `[start,end)`) | ✔ ms | ✔ menit, label open | ✔ | ✔ | ✔ label = open bar | ✔ identik dengan Python | ✔ di memori · ✖ JSONL (F01) |
| Bid OHLC desimal(20,8) | ✔ | ✔ | ✔ | ◐ menerima nilai negatif (F09) | ✔ eksak ke float | ✔ | ✔ di memori · ✖ JSONL |
| Ask OHLC | ✔ | null | ✔, atau null bila tak lengkap | ✔ | — (bid saja) | — | tidak dibandingkan |
| Statistik spread | ✔ dari tick berpasangan | null | null (sengaja tidak diturunkan dari OHLC) | ✔ | — | — | ✔ bila kedua sisi tick |
| `tick_volume` / `trade_volume` | null | ◐ placeholder nol tak konsisten (F02) | ◐ | ✔ | Volume kosong | Volume kosong | — |
| `observed_m1_count`, `grid_complete`, `is_complete` | ✔ | ✔ | ✔ | ✔ | ✔ menolak `grid_complete=false` | via Python | ✔ |
| `available_at_utc` = `bar_end_utc` | ✔ | ✔ | ✔ | ✔ | (implisit) | (implisit) | — |
| `constituents` (raw_file_id, ordinal) | ✔ | ✔ | ✔ | ✔ | — | — | — |
| Manifest / versi / namespace | ✔ | ✔ | ✔ | ✔ | ✔ verifikasi + checksum ulang | — | — |
| Kalender / sesi | ✖ tidak ada | ✖ | ✖ | ✖ | ✖ hanya jendela tanpa celah | ✖ | ◐ peta kalender opaque |

## 5. Matriks verdict adapter dan agregasi

| Komponen | Verdict | Catatan |
|---|---|---|
| XM MT5 M1 | **CONDITIONAL** | Jam redundan, permutasi header, dan pengabaian spread sudah benar. Untuk F04, berkas wajib dipecah di batas DST server, tetapi aturan itu tidak ditegakkan. F02 juga berlaku. |
| XM MT5 tick | **CONDITIONAL** | Offset ms sudah benar. F04 berlaku. Tick ber-quote nol menggagalkan berkas (I3). |
| JForex tick | PASS | Batas half-open, kebijakan ms-sama, presisi, quote bersilang, dan spread nol sudah benar. Catatan F08. |
| HistData M1 / tick | PASS | EST tetap (−5) di sepanjang tahun sudah benar dan tidak terpengaruh DST. Placeholder volume ditegakkan. |
| Dukascopy BI5 | **CONDITIONAL** | Decode, batas chunk, data terpotong, dan offset di luar jam sudah benar. Terdapat F03 (partisi kosong) dan F06 (divisor tanpa pita kewajaran). |
| Sepaul ZIP | PASS (M1 saja) | Layout ditegakkan. Frame tinggi diabaikan dan tidak diperiksa silang. |
| Market Data Lab M1 | PASS (bid saja) | Epoch ms sudah benar. Tidak ada batas epoch yang wajar (F08). Pemasangan sisi bid/ask berada di luar cakupan. |
| CSV M1 generik / berpasangan | PASS | DST lokal menolak waktu yang tak eksis atau ambigu. Ask dari baris campuran membuat seluruh bar menjadi null. |
| Agregasi tick → M1/M5/M15 | **PASS** | Sama dengan referensi independen di semua 24 kasus acak, termasuk batas `end-1ms`/`end`. |
| Agregasi M1 → M5/M15 | **PASS** | Sama dengan referensi independen di 24 kasus. Bar M1 yang belum close pada cutoff dikecualikan. |
| Konsistensi lintas frame | PASS | M15 langsung = M1 yang direagregasi, untuk OHLC, tick_count, spread min/max, dan constituents. |
| Kausalitas / no-lookahead | **PASS** | Prefix invariance terbukti di setiap cutoff menit dan −1 ms. Baris masa depan yang diracun tidak berpengaruh. |
| Penanganan candle hilang | PASS | Tidak ada fabrikasi atau carry-forward. `missing_utc_grid_bars` dihitung terhadap grid UTC mentah. |
| Duplikat / konflik | PASS | Identik dibuang, konflik ditolak. Partisi yang tumpang-tindih, bersarang, berulang, atau CRLF ditolak. |
| Atomisitas publikasi | PASS (POSIX lokal, writer kooperatif) | 6 publisher konvergen. Crash sebelum `rename` tidak terlihat oleh pembaca dan dapat dipulihkan. Tampering ditolak. |
| Fingerprint deterministik | PASS (dengan F05) | Tidak bergantung pada path atau urutan, sensitif terhadap byte input, dan terikat runtime. |

## 6. Register limitasi kalender

| ID | Limitasi | Dampak | Status |
|---|---|---|---|
| CAL-1 | Tidak ada kalender sesi provider/feed di lapisan INT | Celah terjadwal tak bisa dibedakan dari outage, sehingga `is_complete` tidak pernah `true` | NOT VERIFIED |
| CAL-2 | `engine_csv` hanya menerima jendela UTC tanpa celah | Dataset nyata yang melintasi akhir pekan tidak dapat diserahkan ke engine | Memblokir backtest historis |
| CAL-3 | Jam buka/tutup gold bergeser terhadap UTC mengikuti DST AS | Bar pembukaan sesi tampak parsial pada separuh tahun | NOT VERIFIED |
| CAL-4 | Libur (Natal, Tahun Baru, Good Friday) dan early close | Seluruhnya terhitung `missing_utc_grid_bars` | NOT VERIFIED |
| CAL-5 | Offset XM per berkas konstan (F04) | Ekspor yang melintasi DST server bergeser 1 jam tanpa error | Harus dipecah di batas DST dengan evidence |
| CAL-6 | Sumber wall-clock lokal yang melintasi fall-back ditolak utuh (I2) | Ingestion harus memakai stempel UTC atau memecah berkas | Konservatif, dapat diterima |
| CAL-7 | `reconcile()` menerima peta kalender opaque tanpa validasi asal-usul | Selisih kalender antarprovider belum dapat dinilai | NOT VERIFIED |

## 7. Register limitasi skalabilitas

Pengukuran: `bench_scale.py`. Setiap ukuran dijalankan di proses terpisah, dengan
tick sintetis 4 per detik dan satu partisi. Angkanya berlaku untuk mesin audit ini
saja.

| Tick | Input | `build()` | RSS puncak | Keluaran |
|---:|---:|---:|---:|---:|
| 50.000 | 1,7 MB | 1,7 s | 207 MiB | 23,7 MB |
| 200.000 | 6,8 MB | 7,3 s | 441 MiB | 96,3 MB |
| 500.000 | 17,0 MB | 17,9 s | 918 MiB | 241,8 MB |
| 1.000.000 | 34,0 MB | 39,6 s | 1.660 MiB | 484,4 MB |
| M1 berpasangan, 372.000 baris (≈1 tahun) | — | 44,3 s | 2.302 MiB | 537 MiB |

Pertumbuhannya linier. Ekstrapolasi kasar: 10 juta tick ≈ 16 GiB RAM, ≈ 7 menit,
dan ≈ 4,8 GB keluaran dalam satu publikasi. Data tick multi-tahun berada di orde
puluhan juta tick atau lebih, sehingga **tidak layak** diproses dalam satu
publikasi dengan desain sekarang.

| ID | Limitasi |
|---|---|
| SCL-1 | Seluruh observasi dan bar dimuat sebagai list `dict` berisi `Decimal` di memori. Tidak ada streaming atau partisi eksekusi. |
| SCL-2 | `constituents` mengulang setiap tick di tiga frame. Keluaran ≈ 14× input. |
| SCL-3 | Pengecekan tumpang-tindih partisi membutuhkan semua partisi termuat. |
| SCL-4 | Publikasi hanya untuk POSIX lokal dengan writer kooperatif. Penyimpanan objek atau jaringan belum diuji. |
| SCL-5 | Tidak ada branch INT-SCALE. **Skalabilitas volume penuh: NOT VERIFIED.** |

## 8. Verdict

| # | Area | Verdict |
|---|---|---|
| 1 | Integritas kontrak data | **PASS WITH FINDINGS.** Semua keluaran nyata lolos skema Draft 2020-12. Skema lebih longgar daripada runtime (F09), dan JSONL terbitan tidak bisa dikonsumsi `reconcile()` (F01). |
| 2 | Kebenaran adapter | **CONDITIONAL PASS** (hanya fixture sintetis). F04 (offset DST XM) harus ditutup sebelum ingestion XM. F03 dan F06 harus ditutup sebelum ingestion BI5. |
| 3 | Kebenaran agregasi | **PASS.** Cocok dengan referensi independen, kausal, dan tanpa fabrikasi. |
| 4 | Kompatibilitas kalender | **NOT VERIFIED.** Tidak ada kandidat INT-CAL, dan lapisan INT calendar-neutral. |
| 5 | Paritas lintas engine | **PASS**, terbatas pada jendela UTC tanpa celah. Hasil parse dan trade Python ↔ JS identik pada keluaran jembatan, dan paritas regresi 420 trade tetap hijau. |
| 6 | Skalabilitas volume penuh | **NOT VERIFIED.** Tidak ada kandidat INT-SCALE. Pengukuran menunjukkan desain in-memory tidak layak untuk tick multi-tahun. |
| 7 | Kesiapan ingestion dataset terkualifikasi | **NOT READY.** **NO QUALIFIED PROVIDER.** F04, kalender, dan skala masih terbuka. |
| 8 | Kesiapan validasi strategi historis | **BLOCKED.** **PHASE 04 NOT AUTHORIZED.** |

Tidak ada bukti independen yang mengubah status **NO QUALIFIED PROVIDER** maupun
status **BLOCKED** untuk validasi historis.

## 9. Prasyarat eksplisit sebelum Phase 04 dapat dipertimbangkan

1. **Provider terkualifikasi.** Setidaknya satu provider/feed XAUUSD harus lolos
   kualifikasi dengan evidence eksternal tepercaya (`qualification.schema.json`),
   yang terikat pada `dataset_content_sha256` dan digest tepercaya yang diprovisikan
   operator. Saat ini: NO QUALIFIED PROVIDER.
2. **Penutupan F04.** Receipt generator atau adapter XM harus menegakkan pemecahan
   berkas di batas DST server berdasarkan evidence jam broker, atau mendeteksi
   lompatan offset di dalam berkas. Bukti tes harus independen.
3. **Kalender terverifikasi (INT-CAL).** Kalender sesi per provider/feed harus
   tersambung ke `is_complete`, klasifikasi celah, dan jembatan engine, sehingga
   jendela multi-sesi bisa diserahkan ke kedua engine. Harus ada audit independen
   atas kandidat INT-CAL.
4. **Skala terverifikasi (INT-SCALE).** Diperlukan eksekusi berpartisi atau
   streaming dengan batas memori yang terukur pada volume penuh rentang validasi,
   serta audit independen atas kandidat INT-SCALE.
5. **Penutupan F01, F03, dan F06.** Diperlukan decoder JSONL untuk rekonsiliasi,
   penanganan eksplisit partisi BI5 kosong, dan pita kewajaran harga per
   instrumen. F02, F08, dan F09 sebaiknya ikut ditutup.
6. **Rekonsiliasi lintas-provider nyata.** Hasilnya harus terdokumentasi dengan
   ambang dan evidence kalender, tanpa menyimpulkan independensi feed dari korelasi.
7. **Runtime reproduksi dipin.** Versi Python patch dan tzdata harus dipin, karena
   fingerprint terikat runtime (F05). Konsumen harus mem-pin `expected_version`
   (F07).
8. **Urutan validasi `docs/TRADING_PLAN.md` §8 tetap berlaku:** backtest → demo →
   live 0,25% → risiko penuh. Audit ini tidak mengotorisasi satu pun tahap
   tersebut.

## 10. Reproduksi

```bash
git checkout claude/phase-02b-int-iqa-r7c4y0
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-data.txt jsonschema
.venv/bin/python -m pytest -q -rx tests/phase02b_int_iqa
.venv/bin/python tests/phase02b_int_iqa/bench_scale.py 50000 200000 500000 1000000
node web/tests/parity.mjs
```

Tanpa `jsonschema`, tes skema di-skip, sementara tes lainnya tetap berjalan. Tanpa
`node`, tes paritas JS di-skip.

# Q25 · QA independen kualifikasi historis (Paket 2, PR #94)

PAKET-9-20261214 · 14 Desember 2026 · log v1.67 · cloud Linux · fixture sintetis saja

**Verdict: penerimaan independen penuh DITOLAK. Q25 OPEN untuk remediasi. L5 BLOCKED / NOT AUTHORIZED (ditunda owner, Paket 8 C). Phase 04 BLOCKED. Data historis NOT QUALIFIED.**
Sembilan temuan: lima dari putaran 1 direproduksi ulang (F1–F5), empat baru (F6–F9). Tidak ada perubahan implementasi, data asli, berkas campuran, holdout, backtest, transfer, pembelian, pilot atau trading. Reviewer bukan penulis Paket 2.

## 1. Basis, rekonsiliasi dan riwayat review

- **Main hasil fetch:** `4e9e9ac34b2d83a370def79f80949701b6657223` (merge #97, log v1.63). Baseline referensi `f15115538d92d8fe4ce35e6757c9446879114ba2` (merge #94). `git diff` antara keduanya **kosong** untuk `xauusd/kualifikasi/`, kedua JSON konfigurasi, `tests/test_kualifikasi_*` dan `tests/kualifikasi_fixture.py`. Hasil review berlaku untuk kedua SHA.
- **PR saat QA awal:** #94, #95, #96 dan #97 sudah merged. #98 (QA Drive, kandidat v1.64) dan #99 (B19-2021 dokumenter, kandidat v1.61 yang belum direkonsiliasi) masih draft. Pada rekonsiliasi v1.67, #98 dan #99 sudah masuk main `2074f07`. Kode kualifikasi tetap identik.
- **Riwayat Q25.** Putaran 1 dikerjakan sesi lain pada branch yang sama (commit `1325c66`, `9fd6152`; PR #100 dibuka 03:53 UTC dengan basis f151155, sebelum #97 merged). Putaran 2 (dokumen ini) menggabungkan main `4e9e9ac`, menjalankan ulang semua tes, memeriksa ulang setiap klaim putaran 1 terhadap kode, dan menambah tes independen `tests/test_q25_independent_r2.py`. Laporan ini menggantikan teks putaran 1. Tes putaran 1 dipertahankan tanpa perubahan.
- **Paket 8 (#97, kini merged).** Yang relevan untuk historis: **B3/D-01** memprioritaskan ekspor ulang bersih alih-alih memecah berkas campuran tersegel, dan **tidak ada kewenangan membuka, meng-hash atau memproses holdout atau berkas campuran**. **C** menunda L5/backtest historis, Phase 04, holdout dan transfer data owner, serta tidak memberi mandat kustodian B19. Konsekuensinya, runbook Paket 2 §7 langkah 1–6 (pisah validasi dari `df7bcb69…`) **tidak dapat dijalankan** di bawah keputusan ini, karena `pisah` meng-hash seluruh berkas sumber sebelum memisahkan. "B3" pada Paket 8 adalah ID keputusan, bukan B3 kalender.
- Acuan: [Paket 2](XAUUSD_HISTORICAL_ACCELERATION_20261214.md) §0–§9, [Q10](XAUUSD_Q10_PHASE04_READINESS.md), [TRADING_PLAN §7–§8](../docs/TRADING_PLAN.md), `CLAUDE.md`, [Master Log](../XAUUSD_MASTER_PROJECT_LOG.md) §2–§6, [blocker matrix](XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md) dan [keputusan owner](XAUUSD_OWNER_DECISION_PACKAGE_20261214.md). SHA dataset di bawah adalah identitas yang dilaporkan owner dan tidak dihitung ulang.

## 2. Bukti eksekusi

Lingkungan: Linux x86_64 (kernel 6.18), CPython 3.13.18, pytest 9.1.1, NumPy 2.5.3, pandas 3.0.5, zoneinfo sistem `/usr/share/zoneinfo` (tzdata 2026f; paket Python `tzdata` tidak terpasang), `TZ=UTC`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, checkout penuh. Tidak ada klaim CI atau native Windows. Kode yang diuji identik dengan main `4e9e9ac`; tes dijalankan di cabang Q25 setelah merge main.

```bash
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 TZ=UTC
python3 -m pytest -q -p no:cacheprovider tests/test_kualifikasi_*.py                                  # A
python3 -m pytest -q -p no:cacheprovider -rxX tests/test_q25_independent.py                           # B
python3 -m pytest -q -p no:cacheprovider --runxfail tests/test_q25_independent.py                     # C
python3 -m pytest -q -p no:cacheprovider -rxX tests/test_q25_independent_r2.py                        # D
python3 -m pytest -q -p no:cacheprovider --runxfail tests/test_q25_independent_r2.py                  # E
python3 -m pytest -q -p no:cacheprovider tests/test_cloud4.py tests/test_cekdata_q10_independent.py \
    -k 'dst_gap_and_fold_are_not_guessed or cloud4'                                                   # F
python3 -m pytest -q -p no:cacheprovider tests/test_kualifikasi_*.py tests/test_q25_independent.py \
    tests/test_q25_independent_r2.py tests/test_cloud4.py tests/test_cekdata_q10_independent.py       # G
python3 -m pytest -q -p no:cacheprovider --continue-on-collection-errors tests/                       # H
python3 -m xauusd.kualifikasi kesiapan --json                                                         # I
```

| Run | Pass | Fail | Skip | Xfail | XPASS | Deselected | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Paket 2 (bar 18, pisah 22, kalender 18, kesiapan 5) | 63 | 0 | 0 | 0 | 0 | 0 | 0 |
| B · Q25 putaran 1 | 7 | 0 | 0 | 5 | 0 | 0 | 0 |
| C · Q25 putaran 1 tanpa perlakuan xfail | 7 | 5 | 0 | 0 | 0 | 0 | 1 |
| D · Q25 putaran 2 | 12 | 0 | 0 | 5 | 0 | 0 | 0 |
| E · Q25 putaran 2 tanpa perlakuan xfail | 12 | 5 | 0 | 0 | 0 | 0 | 1 |
| F · Cloud 4 + kasus DST Q10 | 30 | 0 | 0 | 0 | 0 | 22 | 0 |
| G · Gabungan | 134 | 0 | 0 | 10 | 0 | 0 | 0 |
| H · Suite penuh, modul yang bisa dikoleksi | 1387 | 1 | 10 | 12 | 0 | 0 | 1 (14 galat koleksi) |
| I · CLI kesiapan | — | — | — | — | — | — | 3 (BLOCKED, 15 gate) |

Run tumpang tindih, jangan dijumlahkan. Semua xfail memakai `strict=True, raises=AssertionError`, sehingga perbaikan memaksa penanda dicabut, dan kegagalan karena error lain tetap tampil sebagai FAIL. Run G memuat seluruh berkas Q10. Tes Q10 yang memanggil `diagnostik` memakai CSV sintetis dan mencegat `run_strategies`, jadi tidak ada strategi yang dijalankan pada data pasar. Putaran 1 melaporkan satu kegagalan sementara karena `data/` tidak ada di sparse checkout. Pada checkout penuh ini 63/63 lulus tanpa langkah tambahan.

### 2a. Suite penuh (run H)

Run H selesai dalam 515,95 detik dengan `--continue-on-collection-errors`: **1387 lulus, 1 gagal, 10 skip, 12 xfail, 14 galat koleksi**, exit 1.

- 14 galat koleksi semuanya `ModuleNotFoundError`: `fastapi` (realtime, independent phase05a_v2, data_pipeline) dan `pyarrow` (phase02b_int*). Satu-satunya kegagalan, `tests/realtime/test_phase_05c_r_independent_qa.py::test_batch_db_cannot_feed_dashboard_or_execution_api`, juga gagal karena `fastapi` tidak terpasang (baris 338).
- Dependensi dari `requirements*.txt` sengaja tidak dipasang, karena memasang paket yang dicantumkan berkas proyek memerlukan persetujuan owner dalam sesi ini. Jadi run H **tidak** membuktikan suite realtime atau pipeline; keduanya di luar lingkup Q25.
- 12 xfail = 10 xfail ketat Q25 (F1–F9) + 2 xfail yang sudah ada di repo. Tidak ada XPASS.
- Semua modul kualifikasi, Cloud 4, `cekdata` dan Q25 terkoleksi dan lulus. Tidak ada kegagalan yang berkaitan dengan `xauusd/kualifikasi/`.

## 3. Verdict per komponen

| Komponen | Verdict | Dasar |
|---|---|---|
| `waktu.py` | **PASS** (sintetis) | Zona wajib eksplisit, tanpa bawaan. Gap/fold Athens 28 Mar dan 31 Okt 2021 ditolak. Oracle independen: 15 Mar 2021 01:00 server = 23:00 UTC (Athens) vs 22:00 UTC (NY+7); 9 Agu 2021 01:45 = 2021-08-08 22:45 UTC di kedua zona. Zona eksplisit tidak membuktikan zona server. F9 untuk pencatatan tzdata. |
| `bar.py` integritas + agregasi | **PASS dengan temuan** | Agregasi O pertama, H maksimum, L minimum, C terakhir untuk M5/M15 pada input berurutan terbalik. PARSIAL, TERPOTONG dan bucket kosong tidak direka. Oracle independen 6.900 menit sesi pada minggu awal DST AS 2021, dengan jeda harian bergeser ke 21:00 UTC. **F5** terbuka: status bucket dihitung dari jumlah bar, sehingga aman hanya bila `periksa_m1` lulus lebih dulu. |
| `pisah.py` + CLI `pisah` | **FAIL** untuk integritas keluaran (**F6**), plus **F8** rendah | Lulus: tujuan holdout dan jendela lewat plafon ditolak sebelum hash, validasi butuh rujukan terpisah, data asli butuh flag, tanda tangan dan reviewer berbeda (ditolak sebelum hash), berhenti di batas akhir bar, byte keluaran dan manifest identik lintas direktori. Gagal: `mandat_id` dapat menulis ke luar direktori keluaran dan menimpa berkas. |
| `manifest.py` | **PASS** untuk hash/JSON kanonik, **FAIL F4** untuk kelayakan provenance | `hak_simpan=False` tetap QUALIFIABLE. |
| `kalender.py` + `historical_calendar_sources.json` | **FAIL** (F1, F2, F7) | Lulus: 8 keluarga dan jendela sesuai §7 (15/15, FOMC 30/60 inklusif, Claims KETATKAN_SL), satu keluarga tanpa sensus memberi UNKNOWN di semua 6.377 titik uji Desember, rilis CPI terlambat memperpanjang blackout, CPI tanpa bukti rilis memberi UNKNOWN, pembatalan berlaku sejak diketahui. Konfigurasi sumber jujur: NOT_QUALIFIED, belum ada sensus, host resmi ditolak proxy. |
| `kesiapan.py` + `historical_readiness.json` | Isi checklist **PASS** untuk snapshot, alat **FAIL F3** sebagai kontrol umum | Checklist valid, 15 gate belum VERIFIED, L5 non-gate BLOCKED, B19 dipecah, D-TZ dicatat per SHA, berkas campuran TERSEGEL. Alat tidak memeriksa inventaris gate, sehingga checklist yang dipangkas bisa READY. Catatan governance G1 di §6. |

## 4. Temuan

| ID | Tingkat | Komponen | Reproduksi | Kriteria uji ulang |
|---|---|---|---|---|
| F1 | Tinggi | kalender | `test_q25_independent.py::test_bukti_pit` | Sensus final tidak boleh menggantikan bukti jadwal point-in-time. CPI terjadwal yang versinya baru diketahui 13:30 UTC memberi CLEAR pada 13:25. Butuh pembeda event terjadwal vs tak terjadwal. Event terjadwal tanpa bukti known_at sebelum jendela harus UNKNOWN. |
| F2 | Tinggi | kalender | `::test_satu_sel` | `kualifikasi()` menerima matriks satu sel sebagai QUALIFIED_PENDING_IQA. Wajib himpunan sel tepat 8 keluarga × 83 bulan untuk target Phase 04 dan karantina kosong. |
| F3 | Tinggi | kesiapan | `::test_inventaris` | Checklist yang hanya memuat L5 dengan status dokumen READY lolos validasi dan memberi READY_FOR_OWNER_AUTHORIZATION. Wajib inventaris gate berversi dan `gate_phase04` bertipe boolean. |
| F4 | Tinggi | manifest | `::test_hak` | `hak_simpan=False` → QUALIFIABLE. Wajib hak positif yang dapat diverifikasi dan rujukan lisensi. |
| F5 | Sedang | bar | `::test_menit_salah`, `test_q25_independent_r2.py::test_bucket_di_jeda_harian_tidak_lengkap` | Status LENGKAP berasal dari jumlah bar. Bar pada detik ke-30 menutupi menit yang hilang. Bucket di jeda harian berisi 15 bar di luar sesi (`n_diharapkan=0`) juga LENGKAP. Cocokkan himpunan menit sesi, tolak bar di luar sesi atau bukan menit. |
| **F6** | **Tinggi** | pisah | `r2::test_mandat_id_tidak_boleh_keluar_dari_direktori_keluaran[relatif, absolut]` | Nama keluaran dibentuk `keluar / f"{mandat_id}.{tujuan}.csv"` lalu `os.rename`. `mandat_id="../korban"` atau path absolut menulis ke luar `--keluar` dan **menimpa berkas yang sudah ada tanpa peringatan**. Pemeriksaan "bukan di checkout Git" hanya berlaku untuk direktori `--keluar`, jadi menurut kode lokasi akhir di dalam checkout tidak tercegah (inferensi, sengaja tidak diuji di checkout). Wajib: `mandat_id` dibatasi ke `[A-Za-z0-9_-]+`, tujuan akhir diverifikasi berada di dalam `--keluar`, publikasi tanpa menimpa. |
| **F7** | Sedang | kalender | `r2::test_claims_tanpa_bukti_rilis_tidak_clear` | Jobless Claims terjadwal yang rilisnya belum terbukti pada waktu t jatuh ke **CLEAR**, padahal keluarga BLACKOUT dalam kondisi sama memberi UNKNOWN. Pada 13:29 dan 13:35 UTC hasilnya KETATKAN_SL, tepat 13:30 CLEAR. Melanggar prinsip bukti hilang ≠ CLEAR. Wajib UNKNOWN atau KETATKAN_SL. |
| **F8** | Rendah | pisah | `r2::test_timeframe_mandat_lebih_kecil_dari_data` | `timeframe_menit` mandat tidak dicocokkan dengan jarak bar atau penjajaran jendela. Berkas M15 dengan mandat M5 dan `akhir` 23:50 UTC menulis bar 23:45 yang sebenarnya selesai 00:00. Untuk bar M1/M5/M15 yang sejajar, batas plafon partisi tetap tidak terlewati, jadi ini bukan kebocoran holdout. Wajib cek jarak bar minimum ≥ timeframe dan batas jendela sejajar timeframe. |
| **F9** | Rendah | waktu/pisah | `python3 -c "from xauusd.kualifikasi import waktu; print(waktu.tzdata_version())"` → `system:/usr/share/zoneinfo` | Manifest mencatat path, bukan versi tzdata. `configs/historical_data.yaml` mematok `timezone_database: "2026.6"`, sistem ini 2026f. Catat versi aktual atau tolak bila tidak bisa dipastikan. Tanpa tes xfail. |

Klaim putaran 1 yang **diperiksa ulang dan dipertahankan**: F1–F5, catatan paparan byte pada `pisah` (seluruh sumber di-hash dan buffer sesudah batas di-decode di memori), `periksa-m1` membaca seluruh input tanpa pemeriksaan mandat, dan nama berkas `*SINTETIS*` bukan bukti otoritas. Saran putaran 1 untuk membatasi `mandat_id` kini menjadi temuan F6 dengan reproduksi.

## 5. Rekonsiliasi item governance

**D-01 (butir 7).** Konfigurasi dan laporan R2 §5 menyatakan dua berkas development (`a5d935ee…` M1, `335d2db9…` M15) sudah terpisah dari berkas campuran `df7bcb69…` (validasi 2023–2024 + holdout). Status itu **dilaporkan owner dan tidak di-hash ulang**. Kesimpulan: **L5 tidak sah menunggu D-01.** D-01 adalah gate Phase 04 (validasi). Yang wajib untuk L5 adalah verifikasi bahwa CSV development fisik tidak memuat bar ≥ 2023-01-01 UTC. Jika verifikasi itu gagal atau tidak bisa dilakukan, jalannya adalah ekspor ulang development bersih sesuai Paket 8 B3, bukan memproses berkas campuran. Teks Paket 8 menyebut "clean development re-export"; owner perlu menegaskan apakah ekspor ulang itu hanya berlaku bila verifikasi gagal, karena berkas development dilaporkan sudah bersih.

**D-TZ per SHA (butir 8).** M1 `a5d935ee…`: Europe/Athens DECIDED owner (#77, v1.47), bukti 4/4 FOMC/NFP masih REPORTED (B18-M1). M15 `335d2db9…`: PENDING, perlu keputusan tertulis tersendiri termasuk 2020-W23 (B18-M15). Keputusan M1 tidak otomatis berlaku untuk M15, dan alat menegakkannya karena zona wajib eksplisit. Data 2023+: PENDING, hanya dengan mandat validasi.

**B19 (butir 9).** B19-2021 (2021-08-09 01:45 server = 2021-08-08 22:45 UTC, baik Athens maupun NY+7) berada di **development**: PENDING pembanding independen dan disposisi kustodian. [#99](https://github.com/2013tib-droid/Xauusd/pull/99) (saat QA masih draft) hanya memberi konteks dokumenter, bukan OHLC. B19-2026 (29 Jan 2026 17:15 server) berada di **holdout**: BLOCKED, dan mandat kustodian tidak diberikan (Paket 8 C). Keduanya tidak boleh digabung kembali menjadi satu baris status.

## 6. Kesiapan menuju L5

L5 adalah backtest diagnostik 2020–2022 dengan `xauusd.diagnostik` (jalur C7/Q10), bukan Phase 04. Jalur itu **tidak memakai** `xauusd.kualifikasi`, kecuali bila kustodian memilih alat ini untuk verifikasi berkas atau agregasi M1→M15. Temuan Q25 menahan L5 hanya bila alat yang bersangkutan dipakai.

**Gate wajib (semuanya harus terpenuhi):**

1. **Owner** mencabut penundaan L5 dari Paket 8 C secara eksplisit dan memberi izin tertulis (O2): SHA, zona, jendela `[2020-01-01, 2023-01-01)` UTC, diagnostik saja dengan asumsi biaya, tanpa blackout berita (B3 NOT QUALIFIED), tanpa klaim profitabilitas.
2. **Owner** memastikan D-TZ untuk SHA yang benar-benar dipakai. Jika L5 memakai M15 `335d2db9…` (jalur Q10), keputusan O1 tertulis termasuk 2020-W23 wajib. Jika L5 memakai M15 hasil agregasi M1 `a5d935ee…`, zona sudah diputuskan, tetapi F5 harus diremediasi atau `periksa_m1` wajib lulus di jendela yang sama, dan transformasi itu masuk D-02.
3. **Kustodian** memverifikasi CSV development fisik pada checkout bersih yang dipatok: SHA cocok, `cekdata` otomatis dan eksplisit pada SHA yang sama, tidak ada bar ≥ 2023-01-01 UTC. STOP, konflik atau drop DST yang tak terjelaskan menghentikan proses. Bila mode verifikasi `pisah` (Paket 2 §7.7) dipakai, hanya dengan mandat dan `mandat_id` alfanumerik sampai F6 diperbaiki.
4. **Owner** memutuskan tertulis kebijakan B19-2021: menunggu pembanding independen, atau berjalan dengan bar ditandai (prosedur Q10).

**Bukan prasyarat L5 (Phase 04 atau keandalan alat):** F1, F2 dan F7 untuk B3. F3 untuk keandalan checklist. F4 untuk PROV. F6 wajib sebelum `pisah` dipakai pada data asli. D-01 validasi, D-02 (kecuali transformasi dipakai), reproduksi independen B18-M1, B2, M5, XSRC, B17, B5, re-freeze dan P1–P7.

**Perbaikan opsional:** F8, F9, otomasi perbandingan manifest lintas host, ringkasan gap visual, fixture lintas versi tzdata.

**G1 (catatan governance, tidak diubah di PR ini).** `syarat_tutup` L5 di `historical_readiness.json` ("D-TZ per SHA + izin tertulis + CSV development fisik") lebih sempit dari governance: tidak menyebut penundaan Paket 8 C, kebijakan B19-2021 dan verifikasi cekdata. Karena L5 `gate_phase04: false`, CLI tidak pernah mengevaluasi kesiapan L5. Engineering sebaiknya menambahkan syarat itu ke checklist, lalu reviewer independen mengujinya.

## 7. Handoff

**Engineering.** Perbaiki F6 dan F7 lebih dulu (keduanya kecil dan berdampak langsung pada integritas dan prinsip fail-closed), lalu F1–F5, F8, F9 dan G1. Jangan mengubah tes Q25 selain mencabut penanda xfail ketika perbaikan membuat tes lulus. Serahkan SHA perbaikan dan bukti run A–G kepada reviewer independen yang bukan penulis perbaikan.

**Owner.** Keputusan O1 (D-TZ M15 `335d2db9…`), O2 (izin L5 dan pencabutan penundaan C), kebijakan B19-2021, dan penegasan apakah ekspor ulang development bersih diperlukan bila verifikasi CSV lulus. Tidak ada tindakan yang diminta untuk holdout, berkas campuran, transfer atau pembelian.

**Kustodian (setelah mandat).** Verifikasi gate 3 di laptop, catat SHA checkout, versi Python dan tzdata serta keluaran perintah. Bukti ke repo hanya SHA, parameter dan disposisi.

Rujukan tes: [`tests/test_q25_independent.py`](../tests/test_q25_independent.py) (putaran 1) dan [`tests/test_q25_independent_r2.py`](../tests/test_q25_independent_r2.py) (putaran 2).

# QA lintas-agen — simulator akun kecil RQ-01 (`xauusd/smallcap/`)

**Tanggal:** 7 Desember 2026.

**Status independensi.** Laporan ini **bukan QA independen.** Penulis simulator adalah Claude (sesi
pengambilalihan engineering), dan peninjau ini juga Claude, hanya di sesi lain. Model, gaya berpikir, dan
kemungkinan titik buta yang sama bisa muncul di kedua sisi. Karena itu laporan ini **tidak menutup B16**
(QA independen simulator). Fungsinya hanya bukti reproduksi, daftar temuan, dan probe yang bisa dipakai ulang oleh
peninjau independen. Penutupan B16 tetap butuh peninjau yang tidak memegang engineering, atau keputusan owner yang
tercatat untuk menerima verifikasi lintas-agen ini.

**Dasar pengujian.** Probe ditulis dari [preregistrasi](XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md),
[amandemen 01](XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md) dan
[dokumen simulator](../docs/SMALL_CAPITAL_SIMULATOR.md), bukan dari klaim di
[handoff](XAUUSD_SMALLCAP_SIMULATOR_QA_HANDOFF.md) atau dari isi `simulate.py`. Oracle skalar
(`scripts/smallcap_qa/_oracle.py`) dirumuskan dari konvensi harga di dokumen. Probe yang gagal adalah temuan
terbuka. Probe tidak diubah agar lolos.

## Objek yang diuji

| Item | Nilai |
|---|---|
| Kandidat awal | `88ab68a2fd3bcefba60a497766c5744995e0c96e` (tree `xauusd/smallcap` `09e419a3…`) |
| Delta v1.21 `initial_equity` | `7a2d3fe5bf7a0d6cee97865f14dc7fe58795e3a9` (tree `xauusd/smallcap` `0d4c3436678a130fa07c73e11568342d1bc914d9`) |
| Checkout tempat probe dijalankan | `main` @ `c535063a082a8d15dcd19c6a7820b3660a48d748`; tree `xauusd/smallcap` identik dengan `7a2d3fe` |
| `simulate.py` sha256 | `04e9740e60a49c49953a788fe9a067c9dcd9e7f6d94ecfb2cafb2195495b0fb8` |
| `bootstrap.py` sha256 | `ccf2a8c15c76b6b68d058441a54bc2ecc15218db7e00c3978143b75ce96f96dc` |
| `run.py` sha256 | `ac4d0a2ebb20de24f11b2f4e36efd3aca667773ea1620c4c64895459bd80dd3c` |
| `units.py` sha256 | `c06e9d54d86fceac306a8e6424f01676a8932689e71a5d2e345ebdc26093096e` |
| `spec.py` sha256 | `e701d047717ead47403eef76391ef5ab18fa47b3c236a2e641deb30b58ffb831` |
| `tests/test_smallcap.py` sha256 | `079c235f0608ae67b6fbf1ca48bf4478a913ad58038fc61abe03907ee1e7f3a4` |
| Lingkungan | Linux container cloud, Python 3.13.18, NumPy 2.5.3, pandas 3.0.5 (bukan pin `requirements.txt`: Python 3.12, NumPy 2.5.5) |

Tidak ada file di `xauusd/`, `tests/`, `.github/`, `XAUUSD_MASTER_PROJECT_LOG.md`, atau laporan PR #16/#20 yang
diubah. Semua yang ditambahkan ada di `scripts/smallcap_qa/` dan laporan ini.

## Ringkasan hasil

| Suite | Hasil |
|---|---|
| `tests/test_smallcap.py` (tes penulis) | **22 passed** |
| `tests/` tanpa 4 folder yang butuh `pyarrow` | **148 passed** (lihat INFO-7) |
| `tests/` penuh | **5 error koleksi**: `ModuleNotFoundError: pyarrow` di container ini, tidak terkait simulator |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30.000 bar |
| Probe lintas-agen `scripts/smallcap_qa/` | **66 passed, 19 failed** |
| Uji mutasi (15 mutan) | tes penulis menangkap **8/15**, probe QA **14/15** |

| Fokus | Verdikt |
|---|---|
| (1) Skip min-lot dan pembulatan ke bawah | **LOLOS** di 3.000 kasus fuzz terhadap oracle pecahan eksak. Satu celah validasi spec (LOW-2). |
| (2) Margin dan stop-out di mark terburuk | Ekuitas mark terburuk **benar**. Margin **tidak** dinilai ulang di harga mark, sehingga hasilnya optimistis untuk short (MED-1). |
| (3) Spread, komisi, slippage | **LOLOS**: spread sekali, komisi dua sisi, slippage masuk dan keluar, financing, serta tiap pengali stress cocok dengan oracle di 2.000 kasus. |
| (4) Bootstrap per segmen reprodusibel | **LOLOS**: cocok persis dengan implementasi ulang, prefix-stabil, sama lintas proses, dan memakai common random draws lintas stress. Floor 30 per jalur belum dilaporkan (MED-4). |
| (5) Wilson dan batas censoring | **LOLOS** terhadap rumus kuadrat referensi (selisih ≤ 1e-12). Ada artefak float di k = 0 dan k = n (LOW-4). |
| (6) Rasio USD 100 @ 10 oz vs USD 1.000 @ 100 oz | **LOLOS**, termasuk bootstrap dan probabilitas laporan, **asalkan** komisi dan financing per lot ikut diskalakan (INFO-3). Tabel modal minimum amandemen 01 cocok. |
| (7) Mode sintetis menolak input tak berlabel | **GAGAL**: `--synthetic --units file.csv` memproses file apa pun dan mencapnya SYNTHETIC (HIGH-1). |

## Temuan

### HIGH

**HIGH-1 — Mode `--synthetic` menerima aliran unit apa pun dan mencapnya SYNTHETIC.**
`run.main` memuat `--units` kalau argumen itu diberikan, termasuk bersama `--synthetic`. `evaluate(...,
synthetic=True)` juga tidak memeriksa asal unit. Akibatnya gerbang "spec qualified **dan** unit qualified" bisa
dilewati hanya dengan menambah `--synthetic`. Data pasar yang belum qualified, misalnya ekspor 2024 yang belum lolos
Phase 04, bisa dijalankan sebelum otorisasi, dan hasilnya tetap berlabel `SYNTHETIC — mekanika saja`. Label itu
justru menyesatkan karena isinya data nyata. Ini kebalikan dari tujuan gerbang.
- Probe: `test_p7_gate_and_inputs.py::test_synthetic_mode_refuses_unlabeled_units_api` dan `..._cli`, keduanya
  **FAIL** (`DID NOT RAISE`). Aliran uji bertanggal 2024 dan tidak berasal dari `synthetic.make_units`.
- Saran: di mode sintetis, tolak `--units`, atau wajibkan penanda asal yang dapat diverifikasi (misalnya parameter
  generator dan hash yang dibangkitkan ulang lalu dicocokkan). Di `evaluate`, terima `synthetic=True` hanya untuk
  aliran yang terbukti berasal dari generator.

### MED

**MED-1 — Margin level saat stop-out memakai margin di harga entry, bukan di harga mark.**
`margin = lots × cs × entry_mid / lev` dihitung sekali, lalu `level = worst / margin`. Preregistrasi meminta
"margin and stop-out on executable bid/ask marks". Di MT5, margin emas mengikuti harga berjalan. Untuk short, harga
mark adverse lebih tinggi dari entry, sehingga margin sebenarnya lebih besar dan margin level lebih rendah.
Simulator jadi **optimistis** (stop-out terlewat). Untuk long, arahnya konservatif.
- Probe: `test_p2_margin_stopout.py::test_short_margin_level_uses_margin_revalued_at_mark` **FAIL**. Contohnya:
  short 0,02 lot, leverage 1:40, stop-out 50%, ask mark 2024,70. Ekuitas di mark terburuk USD 50,30. Level dengan
  margin entry 50,30% (simulator: tidak stop-out). Level dengan margin dinilai ulang 49,69% (seharusnya stop-out).
- Probe arah long (`test_long_margin_at_entry_is_conservative_direction`) **PASS**.
- Dampak praktis pada leverage 1:500 dengan risiko 0,5–7% kecil, karena stop-out umumnya terjadi lewat ekuitas
  ≤ 0. Dampaknya membesar pada stress `leverage_x0.5`, spec akun cent dengan leverage rendah, atau gap besar.

**MED-2 — Aliran kronologis tidak di-stress.**
`evaluate` memanggil `chronological(..., stress_set()[0], ...)`, yaitu skenario base saja. Preregistrasi meminta
"Stress the qualified chronological streams **and** the same sampled blocks". Saat ini hanya jalur bootstrap yang
di-stress. Arm NOT EVALUABLE (< 30 trade) tidak mendapat bootstrap, jadi arm itu sama sekali tidak punya angka
stress, termasuk jumlah skip di bawah spread ×1,5 atau leverage ×0,5. Padahal angka itu deskriptif, bukan
inferensial.
- Probe: `test_p7_gate_and_inputs.py::test_chronological_stream_is_stressed` **FAIL**.

**MED-3 — Harga non-finite lolos validasi dan meracuni hasil tanpa error.**
`Unit.validate` memakai perbandingan (`>= 0`, `> 1e-9`), dan perbandingan dengan NaN selalu `False`. Hasilnya:
- NaN di `entry_mid`, `stop`, `exit_mid`, `adverse_mid`, `favorable_mid`, `entry_spread`, serta `inf` di
  `favorable_mid` dan `entry_spread`, semuanya diterima (8 probe parametrik **FAIL**).
- `exit_mid = NaN` membuat ekuitas akhir `NaN`, `ruin = False`, dan semua trade sesudahnya ikut NaN
  (`test_nan_does_not_silently_poison_results` **FAIL**). `stop = NaN` menghasilkan skip `MIN_LOT` diam-diam,
  sehingga statistik kelayakan min-lot menggelembung.
- `load_csv` memakai `float(v)`, yang menerima teks `nan` dan `inf` dari CSV. Ekspor broker yang cacat bisa masuk.
- Saran: `math.isfinite` untuk semua harga dan spread di `validate`.

**MED-4 — Jalur bootstrap bisa berada di bawah floor 30 trade tertutup tanpa terlihat di laporan.**
Jalur dipangkas ke jumlah **draw** (= jumlah trade tertutup kronologis), lalu sizing dan skip diulang. Karena itu,
jumlah trade tertutup per jalur bisa lebih kecil. Di data sintetis bawaan, arm 2% fixed mengeksekusi 42 trade
kronologis, tetapi sekitar **31% jalur bootstrap punya < 30 trade tertutup** (2.000 jalur; adaptive 33%). Laporan
hanya memuat `skip_rate_min_lot` rata-rata. Preregistrasi menyebut floor berlaku "to each applicable evaluation
sample" dan "trim each path to the observed OOS closed-trade count". Tafsiran penulis (pangkas ke jumlah draw)
masuk akal, tetapi tidak dicatat sebagai tafsiran dan efeknya tidak dilaporkan.
- Probe: `test_p4_bootstrap.py::test_bootstrap_reports_under_floor_paths` **FAIL** (tidak ada kunci trade
  tertutup per jalur).
- Perlu keputusan yang dicatat: laporkan distribusi trade tertutup per jalur dan pangsa jalur di bawah floor, atau
  definisikan ulang pemangkasan lewat amandemen.

**MED-5 — Jalur "QUALIFIED INPUT" hanya bergantung pada pernyataan sendiri.**
Jalur non-sintetis hanya butuh `"qualified": true` di JSON spec dan flag `--units-qualified`. Tidak ada manifest,
hash, `effective_date`, atau `source` yang diperiksa. Teks bantuan CLI menjanjikan "hanya dengan manifest
kualifikasi data independen", tetapi tidak ada argumen manifest. Output lalu dicap `QUALIFIED INPUT`.
- Probe karakterisasi `test_qualified_path_is_self_declared` **PASS**: probe ini mendokumentasikan bahwa jalur
  tersebut memang jalan tanpa bukti apa pun.
- Saran: wajibkan manifest kualifikasi (hash unit, hash spec, ID peninjau, tanggal efektif) dan tolak spec
  `qualified: true` yang `effective_date` atau `source`-nya kosong.

### LOW

**LOW-1 — Validasi unit tidak menangkap tiga inkonsistensi data.** (3 probe **FAIL**)
- Stop long di antara bid entry dan mid (misalnya 1999,95 dengan bid 1999,90) diterima. Stop itu sudah tersentuh
  saat entry. Validasi membandingkan stop dengan `entry_mid`, padahal dokumen mendefinisikan stop di sisi eksekusi.
- `exit_reason = STOP` diterima walaupun mark adverse tidak pernah mencapai stop.
- `nights` negatif diterima, dan itu mengubah financing menjadi kredit.

**LOW-2 — `BrokerSpec` menerima `max_lot < min_lot`.** Spec seperti itu membuat semua peluang ter-skip `MIN_LOT`
diam-diam. Hasilnya terlihat seperti "modal tidak cukup", padahal spec-nya yang salah ketik. Spec ini perlu ditolak
saat dimuat. (`test_spec_rejects_max_lot_below_min_lot` **FAIL**.)

**LOW-3 — Risiko rencana tidak memuat financing.** Kerugian realisasi bisa melampaui anggaran base rate pada trade
yang menginap dengan swap mahal. `test_planned_risk_includes_costs_but_not_financing` (karakterisasi, **PASS**)
memperlihatkan risiko rencana 6,2% (anggaran 7%) tetapi kerugian realisasi 9,6%, dengan financing yang sengaja
ekstrem (USD 50 per lot per malam × 3 malam) dan exit 0,10 di bawah stop. Preregistrasi meminta stop diberi harga "with executable side prices
and costs". Apakah financing yang belum diketahui saat entry termasuk "costs" perlu diputuskan dan dicatat.

**LOW-4 — Artefak float di Wilson.** Untuk k = n, batas atas bisa `0,9999999999999999 < p̂ = 1`. Untuk k = 0, batas
bawah bisa sekitar 1e-17 > 0. Kalau semua jalur kena atau censored, `bound_high_wilson95` jatuh di bawah
`bound_high` yang dibungkusnya. Nilainya tidak material, tetapi JSON memuat interval yang tidak membungkus
estimasinya sendiri. (`test_wilson_upper_never_below_point_estimate_exact` **FAIL**. Contohnya (0,3), (10,10),
(13,13).) Saran: untuk k = 0 dan k = n, kembalikan 0 dan 1 secara eksak.

### INFO

- **INFO-1 — Epsilon di floor.** `floor(x + 1e-9)` bisa membulatkan rasio 0,9999999995 naik menjadi 1 step.
  Kelebihan risiko relatif terukur ≤ 1e-9 (`test_epsilon_in_floor_is_bounded` PASS). Tidak material.
- **INFO-2 — Margin skip.** Kriteria skip adalah `margin(mid) > ekuitas pra-entry`, bukan free margin sesudah biaya
  masuk di harga ask/bid. Selisihnya kecil, tetapi tafsiran ini belum tercatat di dokumen.
- **INFO-3 — Kesetaraan rasio bersyarat.** USD 100 @ 10 oz setara persis dengan USD 1.000 @ 100 oz di semua 12 arm,
  6 stress, jalur acak, dan probabilitas laporan, **hanya jika** komisi dan financing per lot diskalakan
  sebanding (probe PASS). Dengan komisi per lot yang sama (tidak diskalakan), kesetaraan pecah
  (`test_unscaled_per_lot_cost_breaks_equivalence` PASS sebagai karakterisasi). Tes penulis memakai komisi 0,
  jadi syarat ini tidak terlihat. Biaya akun cent harus diambil dari spec cent sendiri, sesuai amandemen 01 §5.
- **INFO-4 — Tabel modal minimum amandemen 01** cocok dengan `required_equity` di 24 sel (PASS). Batas
  `required_equity` juga konsisten dengan simulator (eksekusi di +1e-6, skip di −1e-6) **jika** argumen biaya diisi
  biaya pulang-pergi simulator yang sebenarnya, yaitu ½ spread entry + 2 × slippage (stop berada di sisi
  eksekusi). Angka 0,30 di tabel adalah asumsi preregistrasi, bukan keluaran simulator.
- **INFO-5 — Segmen < 5 unit.** Blok melingkar di dalam segmennya sendiri, sehingga satu blok bisa mengulang unit
  yang sama (segmen 3 unit: 5 posisi, 3 unit unik). Ini konsisten dengan "circular … keep blocks within a
  continuous OOS segment", tetapi bisa memperkecil varians. Sebaiknya dicatat di dokumen.
- **INFO-6 — Tafsiran yang sudah didokumentasikan penulis** dan diterima peninjau ini: HWM dinaikkan oleh mark
  terbaik sebelum mark terburuk (konservatif untuk drawdown, dan memakai informasi yang sudah ada saat sizing
  berikutnya), stop-out dieksekusi di mark terburuk, dan bootstrap bersyarat pada trade yang dieksekusi. Probe
  no-lookahead (`test_no_lookahead_in_sizing`) PASS: lot ke-0..40 tidak berubah saat hasil trade ke-40 diubah.
- **INFO-7 — Lingkungan.** `pyarrow` tidak terpasang di container ini, sehingga 4 folder `tests/` gagal
  dikoleksi. Folder itu tidak terkait simulator. Versi Python dan NumPy di sini berbeda dari pin. Hash laporan
  sintetis (`paths=300`) di lingkungan ini adalah
  `046f75e89f3f60f2cc35bb43282d8ca13aa9d9d8fd7baeb8f28a527b37c810c1`. Probe hanya memeriksa kesamaan hash
  lintas proses, bukan nilai hash ini, karena aliran PCG64 → `integers` tidak dijamin stabil lintas versi NumPy.

## Uji mutasi

`scripts/smallcap_qa/mutation_probe.py` menerapkan 15 mutasi pada **salinan** paket di direktori sementara, lalu
menjalankan tes penulis dan probe ini. Sebuah mutan dihitung tertangkap kalau ada kegagalan baru dibanding baseline.
19 probe yang sudah gagal di baseline tidak dihitung.

| Mutan | Tes penulis | Probe QA |
|---|---|---|
| M01 lot dibulatkan ke atas | TERTANGKAP (8) | TERTANGKAP (14) |
| M02 urutan MIN_LOT/MARGIN dibalik | lolos | TERTANGKAP (2) |
| M03 batas censored dibuang | TERTANGKAP (1) | TERTANGKAP (1) |
| M04 stop-out dinilai di harga exit | TERTANGKAP (13) | TERTANGKAP (36) |
| M05 ambang 50% tetap USD 50 | lolos | TERTANGKAP (6) |
| M06 blok menyeberang segmen | TERTANGKAP (1) | TERTANGKAP (4) |
| M07 spread dihitung dua kali di exit | TERTANGKAP (3) | TERTANGKAP (3) |
| M08 komisi satu sisi | lolos | TERTANGKAP (1) |
| M09 seed bergeser | lolos | TERTANGKAP (3) |
| M10 stress leverage diabaikan | lolos | TERTANGKAP (1) |
| M11 Wilson z = 1,645 | TERTANGKAP (1) | TERTANGKAP (11) |
| M12 gerbang sintetis dibuang | TERTANGKAP (1) | TERTANGKAP (1) |
| M13 HWM tidak dinaikkan mark terbaik | lolos | lolos |
| M14 slippage keluar tak masuk risiko | TERTANGKAP (1) | TERTANGKAP (8) |
| M15 bootstrap tidak dipangkas | lolos | TERTANGKAP (2) |

Angka dalam kurung adalah jumlah tes yang menjadi gagal. **Tertangkap: tes penulis 8/15, probe QA 14/15.**

Catatan:
- **M05 lolos dari tes penulis.** Ambang 50% yang dikunci kembali ke USD 50 tetap lolos dari
  `test_half_capital_threshold_scales_with_initial_equity`. Di modal 1.000, ekuitas terendah 948,70 tidak
  melewati USD 50 maupun 500, dan di modal 100 kedua ambang itu sama. Jadi tes itu tidak membedakan ambang yang
  diskalakan dari ambang tetap. Probe `test_hit50_counts_intra_trade_worst_mark_scaled` dan probe rasio
  menangkapnya.
- **M02, M08, M09, M10, M15 juga lolos dari tes penulis**: urutan skip, komisi dua sisi, seed, stress leverage,
  dan pemangkasan jalur tidak dikunci oleh tes penulis.
- **M13 lolos dari kedua suite.** Tafsiran "HWM dinaikkan mark terbaik sebelum mark terburuk" (INFO-6) tidak
  dikunci oleh tes mana pun. Kalau tafsiran ini dipertahankan, perlu tes tangan yang memakai sizing adaptive
  setelah trade yang mark terbaiknya di atas HWM lama.

## Perintah reproduksi

```bash
git checkout <SHA commit laporan ini>      # tree xauusd/smallcap = 0d4c3436… (sama dengan 7a2d3fe)
git rev-parse HEAD:xauusd/smallcap         # harus 0d4c3436678a130fa07c73e11568342d1bc914d9
python3 -m pytest -q tests/test_smallcap.py                              # 22 passed
python3 -m pytest -q -p no:cacheprovider -rf scripts/smallcap_qa/        # 66 passed, 19 failed (temuan di atas)
python3 scripts/smallcap_qa/mutation_probe.py                            # tabel mutasi (± 15 menit)
node web/tests/parity.mjs
```

Untuk menguji checkout lain (misalnya perbaikan), arahkan probe ke checkout itu:
`SMALLCAP_QA_ROOT=/path/checkout python3 -m pytest -q -p no:cacheprovider scripts/smallcap_qa/`.
Setelah perbaikan, probe yang sekarang FAIL seharusnya menjadi PASS **tanpa diubah**. Pengecualiannya MED-4 dan
LOW-3, yang butuh keputusan tafsiran lebih dulu.

## Yang tidak dicakup

Alat ekspor MT5 (`tools/owner/export_mt5_symbol_spec.py`), kualitas strategi, data historis, kalender, dan spec
broker yang sebenarnya. Belum ada data qualified, dan simulator ini belum boleh dijalankan pada data nyata sampai
Phase 04 diotorisasi. TRADING_PLAN §3.2 dan §8 tetap berlaku: angka sintetis bukan bukti edge, dan risiko 5–7%
adalah skenario riset, bukan izin live.

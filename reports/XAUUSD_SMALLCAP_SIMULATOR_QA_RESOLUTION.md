# Penyelesaian temuan QA lintas-agen — simulator akun kecil RQ-01

**Tanggal:** 8 Desember 2026.

**Dasar:** [laporan QA lintas-agen](XAUUSD_SMALLCAP_SIMULATOR_CROSS_AGENT_QA.md). Prioritas dari owner: HIGH-1 dan
MED-1 sampai MED-5 harus diselesaikan dan diuji ulang. **Tidak ada angka probabilitas profit atau risk of ruin
yang dikutip di laporan ini.** Simulator belum memenuhi syarat untuk itu (lihat "Status").

**Status independensi.** Perbaikan ini ditulis Claude, dan pengujian ulangnya juga dilakukan Claude. Ini **bukan
QA independen** dan **tidak menutup B16**. Probe QA lintas-agen di `scripts/smallcap_qa/` **tidak diubah**.

## Ringkasan

| Temuan | Status | Perbaikan | Bukti |
|---|---|---|---|
| HIGH-1 label SYNTHETIC untuk data apa pun | **Diperbaiki** | `make_units` mengembalikan `SyntheticStream` (parameter generator + SHA-256 isi). `evaluate(synthetic=True)` membangkitkan ulang aliran dan menolak aliran lain, termasuk yang isinya diubah. CLI menolak `--synthetic` bersama `--units`/`--manifest`. | Probe `test_synthetic_mode_refuses_unlabeled_units_api` dan `_cli` **PASS**; 3 tes penulis baru. |
| MED-1 margin stop-out di harga entry | **Diperbaiki** | Margin level memakai margin di harga mark eksekusi terburuk. Untuk long, margin entry dipertahankan karena lebih besar, sehingga tetap konservatif. | Probe `test_short_margin_level_uses_margin_revalued_at_mark` **PASS**; probe arah long tetap PASS; 2 tes penulis baru. |
| MED-2 aliran kronologis tidak di-stress | **Diperbaiki** | Tiap arm mendapat `chronological_stress` untuk 5 skenario stress, termasuk arm NOT EVALUABLE (deskriptif). Markdown memuat tabel "Stress kronologis". | Probe `test_chronological_stream_is_stressed` **PASS**; 3 tes penulis baru (termasuk kecocokan dengan simulasi langsung). |
| MED-3 NaN/inf lolos validasi | **Diperbaiki** | `Unit.validate` menolak nilai bukan angka berhingga di semua 9 kolom harga/spread. `load_csv` menolak teks `nan`/`inf` dengan nomor baris. `BrokerSpec` menolak nilai numerik tak berhingga. | 8 probe parametrik dan `test_nan_does_not_silently_poison_results` **PASS**; 29 tes penulis baru. |
| MED-4 jalur bootstrap < floor tak terlihat | **Diperbaiki (pelaporan)**; keputusan tafsiran **menunggu owner** | Per stress dilaporkan `closed_trades_per_path` (min/p5/p50/p95/max), `paths_under_floor`, `share_paths_under_floor`. Tafsiran pemangkasan dicatat di laporan (`bootstrap_trim`) dan dokumen. Kolom "Jalur < 30 trade" ditambahkan di markdown. | Probe `test_bootstrap_reports_under_floor_paths` **PASS**; tes penulis mencocokkan hitungan dengan simulasi ulang. |
| MED-5 QUALIFIED INPUT hanya pernyataan diri | **Diperbaiki** | Jalur non-sintetis mewajibkan spec qualified dengan `source` dan `effective_date` ISO, serta manifest (`--manifest`) yang `units_sha256` dan `spec_sha256`-nya cocok, `reviewer_independent: true`, tanggal tinjauan/efektif, dan rujukan otorisasi Phase 04. `--units-qualified` dihapus dari CLI. | Probe karakterisasi `test_qualified_path_is_self_declared` sekarang **FAIL**, dan itu memang tujuannya (lihat di bawah); 3 tes penulis baru. |

Ikut diperbaiki karena kecil dan tidak bertabrakan: **LOW-4** (Wilson eksak di k = 0 dan k = n), **LOW-1 sebagian**
(stop di dalam spread entry dan `nights` negatif ditolak).

## Hasil uji ulang

Lingkungan: container cloud Linux, Python 3.13.18, NumPy 2.5.3, pandas 3.0.5 (bukan pin `requirements.txt`).

| Suite | Sebelum | Sesudah |
|---|---|---|
| `tests/test_smallcap.py` | 22 passed | **65 passed** |
| `tests/` penuh | — | **523 passed, 3 xfailed** (setelah `pyarrow`, `duckdb`, `tzdata` dipasang di container; tanpa itu 101 tes pipeline gagal dengan atau tanpa perubahan ini) |
| `node web/tests/parity.mjs` | cocok | **cocok** (9 kasus, 420 trade, 30.000 bar; simulator tidak punya port web) |
| Probe QA `scripts/smallcap_qa/` | 66 passed, 19 failed | **81 passed, 4 failed** |

### Empat probe yang masih gagal, dan alasannya

1. `test_qualified_path_is_self_declared` (MED-5). Ini probe **karakterisasi**: ia mencatat bahwa jalur qualified
   bisa jalan tanpa bukti. Sekarang jalur itu ditolak, jadi probe gagal. Kegagalan ini adalah bukti perbaikan.
2. `test_bootstrap_draws_only_executed_trades_and_common_draws_across_stress` (P4). Probe ini memata-matai
   `simulate` dan mengasumsikan **tepat satu** panggilan kronologis per arm (`calls[0]`, lalu `calls[1:]` dianggap
   bootstrap). Perbaikan MED-2 sengaja menambah 5 panggilan kronologis per arm, sehingga asumsi itu tidak bisa
   dipenuhi tanpa membatalkan MED-2. Sifat yang sebenarnya diuji probe ini (common random draws, indeks hanya
   dari trade yang dieksekusi, panjang jalur = jumlah trade tertutup) dikunci ulang oleh tes penulis
   `test_med2_bootstrap_still_uses_common_draws_from_executed_trades`, yang memisahkan panggilan menurut jumlah
   jalur. Probe P4 perlu diperbarui oleh peninjau, bukan oleh penulis perbaikan.
3. `test_spec_rejects_max_lot_below_min_lot` (LOW-2). **Tidak diperbaiki.** Fuzz P1
   (`test_lots_are_floor_of_budget_and_never_exceed_it`) sendiri membangkitkan spec `min_lot = 1,0` dengan
   `max_lot = 0,5`. Kalau spec seperti itu ditolak, fuzz P1 gagal. Kedua probe saling bertentangan. Peninjau perlu
   memutuskan dulu mana yang benar.
4. `test_stop_exit_requires_adverse_reaching_stop` (LOW-1 bagian b). **Tidak diperbaiki.** Saat dicoba, generator
   sintetis bawaan sendiri melanggarnya: trade rugi dibangkitkan dengan `exit_mid = round(stop + ½ spread, 2)`,
   sehingga bid di mark adverse bisa 0,005 di atas stop. Contohnya long dengan stop 2638,88 dan adverse 2639,01:
   bid 2638,885. Memperbaikinya berarti mengubah generator dan semua angka sintetis. Itu di luar cakupan HIGH/MED
   dan dicatat sebagai temuan terbuka baru: **generator sintetis membuat trade STOP yang secara harga tidak
   menyentuh stop (selisih pembulatan ≤ 0,005)**.

### Uji mutasi

`scripts/smallcap_qa/mutation_probe.py` tidak bisa dijalankan apa adanya. Mutan M12 menunjuk ke baris gerbang
lama yang sudah tidak ada. Uji ulang memakai **salinan** skrip di luar repo dengan dua perubahan. Pertama, M12
diarahkan ke gerbang baru (`if problems:` → `if False:`). Kedua, ditambah 8 mutan N01–N08 yang membatalkan
masing-masing perbaikan. Hasilnya:

Baseline: tes penulis gagal 0, probe QA gagal 4 (empat probe di atas).

| Mutan | Tes penulis | Probe QA |
|---|---|---|
| M01 lot dibulatkan ke atas | TERTANGKAP (12) | TERTANGKAP (15) |
| M02 urutan MIN_LOT/MARGIN dibalik | lolos | TERTANGKAP (2) |
| M03 batas censored dibuang | TERTANGKAP (1) | TERTANGKAP (1) |
| M04 stop-out dinilai di harga exit | TERTANGKAP (21) | TERTANGKAP (37) |
| M05 ambang 50% tetap USD 50 | lolos | TERTANGKAP (6) |
| M06 blok menyeberang segmen | TERTANGKAP (1) | TERTANGKAP (3) |
| M07 spread dihitung dua kali di exit | TERTANGKAP (3) | TERTANGKAP (3) |
| M08 komisi satu sisi | lolos | TERTANGKAP (1) |
| M09 seed bergeser | lolos | TERTANGKAP (3) |
| M10 stress leverage diabaikan | lolos | TERTANGKAP (1) |
| M11 Wilson z = 1,645 | TERTANGKAP (1) | TERTANGKAP (11) |
| M12 gerbang sintetis dibuang | TERTANGKAP (1) | lolos |
| M13 HWM tidak dinaikkan mark terbaik | lolos | lolos |
| M14 slippage keluar tak masuk risiko | TERTANGKAP (1) | TERTANGKAP (8) |
| M15 bootstrap tidak dipangkas | TERTANGKAP (2) | TERTANGKAP (1) |
| N01 HIGH-1 bukti asal sintetis diabaikan | TERTANGKAP (1) | TERTANGKAP (2) |
| N02 HIGH-1 CLI menerima --units dengan --synthetic | TERTANGKAP (1) | TERTANGKAP (1) |
| N03 MED-1 margin kembali ke harga entry | TERTANGKAP (1) | TERTANGKAP (1) |
| N04 MED-2 stress kronologis dibuang | TERTANGKAP (3) | lolos |
| N05 MED-3 cek berhingga dibuang | TERTANGKAP (15) | TERTANGKAP (8) |
| N06 MED-4 jalur < floor tidak dihitung | TERTANGKAP (1) | lolos |
| N07 MED-5 hash unit tidak dicek | TERTANGKAP (1) | lolos |
| N08 MED-5 manifest tidak diverifikasi | TERTANGKAP (2) | lolos |

Angka dalam kurung adalah jumlah tes yang menjadi gagal. **Tertangkap: tes penulis 17/23, probe QA 17/23,
gabungan 22/23.** Sebelum perbaikan, tes penulis menangkap 8/15 mutan asli. Sekarang 9/15, dan 8/8 mutan baru N01–N08.

Catatan:
- **M13 masih lolos dari kedua suite**, sama seperti sebelumnya. Tafsiran "HWM dinaikkan mark terbaik sebelum
  mark terburuk" (INFO-6) belum dikunci tes mana pun. Itu di luar cakupan HIGH/MED dan tetap terbuka.
- **M02, M05, M08, M09, M10 hanya tertangkap probe QA.** Tes penulis belum mengunci urutan skip, ambang 50% yang
  diskalakan, komisi dua sisi, seed, dan stress leverage. Tidak ditambah di sini karena di luar cakupan.
- **M12, N04, N06, N07, N08 hanya tertangkap tes penulis.** Probe QA tidak punya kasus untuk perilaku baru
  (manifest dengan hash yang benar atau salah, isi `chronological_stress`, angka `paths_under_floor`). Untuk
  M12, manifest masih memblokir input tak-qualified sebagai lapisan kedua, sehingga probe gerbang tetap PASS.
  Untuk N04, probe MED-2 hanya memeriksa adanya kunci bernama "stress", dan mutan menyisakan kunci itu kosong.
  Peninjau independen sebaiknya menambah probe untuk kelima perilaku ini.
- Salinan skrip yang dipakai tidak di-commit. Perubahannya hanya definisi M12 dan tambahan N01–N08 seperti
  dijelaskan di atas. `mutation_probe.py` di repo perlu disesuaikan peninjau untuk M12.

## Keputusan yang masih dibutuhkan

- **MED-4.** Probabilitas saat ini dihitung atas semua jalur bootstrap, termasuk jalur dengan < 30 trade tertutup,
  dan pangsa jalur itu dilaporkan. Mengecualikan jalur < floor, atau mendefinisikan ulang pemangkasan, mengubah
  definisi probabilitas. Itu harus lewat amandemen preregistrasi dan keputusan owner, bukan perubahan kode diam-diam.
- **LOW-2 vs fuzz P1** dan **LOW-1b vs generator**: lihat di atas.
- **LOW-3** (financing di risiko rencana) tetap menunggu keputusan tafsiran.
- **B16** tetap terbuka sampai ada peninjau independen atau keputusan owner yang tercatat.

## Status

Simulator **belum memenuhi syarat** untuk dipakai sebagai dasar angka probabilitas profit atau risk of ruin:

- belum ada QA independen (B16);
- keputusan MED-4 belum diambil;
- belum ada data qualified, manifest kualifikasi, atau otorisasi Phase 04, sehingga jalur non-sintetis memang
  tidak bisa dijalankan;
- keluaran sintetis hanya mencerminkan asumsi generator (win rate 60%, RR 1,5), bukan pasar.

TRADING_PLAN §3.2 dan §8 tetap berlaku: angka sintetis bukan bukti edge, dan risiko 5–7% adalah skenario riset,
bukan izin live.

## Pembaruan 8 Desember 2026: tes untuk mutan yang lolos

**Yang diubah:** hanya `tests/test_smallcap.py` (6 tes baru) dan `scripts/smallcap_qa/mutation_probe.py`.
Logika simulator (`xauusd/smallcap/`) **tidak disentuh**. Tes dan probe ini juga ditulis Claude, jadi ini tetap
**bukan QA independen** dan **tidak menutup B16**.

Tes baru, masing-masing dengan angka hitungan tangan:

| Tes | Perilaku yang dikunci |
|---|---|
| `test_m02_min_lot_is_checked_before_margin` | Peluang yang gagal lot minimum **dan** margin dicatat `MIN_LOT`, bukan `MARGIN`. |
| `test_m05_half_capital_threshold_is_half_of_initial_equity_not_50_usd` | Modal 1.000, ekuitas terendah 384,40: kena 50% (ambang 500), padahal masih jauh di atas USD 50. |
| `test_m08_commission_is_charged_on_both_sides_in_sizing` | Komisi 2 × 20 masuk risiko per lot: 0,01 lot (bukan 0,02), risiko rencana 3,60%. Kasus short lama: 6,81%, bukan 6,705%. |
| `test_m09_bootstrap_uses_preregistered_seed` | `SEED = 20261207`, dan awal blok sama dengan draw PCG64 ber-seed itu. Dibandingkan dengan NumPy di proses yang sama, bukan dengan angka beku. |
| `test_m10_leverage_stress_halves_leverage_in_margin_check` | Di 1:25 trade masuk; stress `leverage_x0.5` membuatnya skip `MARGIN`. |
| `test_m13_hwm_is_raised_by_best_mark_before_worst_mark` | Mengunci tafsiran yang **sudah terdokumentasi** (`docs/SMALL_CAPITAL_SIMULATOR.md`, "Batas yang disengaja"), yang diterima QA lintas-agen sebagai INFO-6. MaxDD MTM dihitung dari HWM mark terbaik 123,40, dan sizing adaptive berikutnya dipotong ×0,75. |

`mutation_probe.py` diperbaiki dengan tiga perubahan. M12 sekarang menunjuk gerbang baru (`if problems:` →
`if False:`). Mutan N01–N08 ditambahkan. Mutan juga boleh berisi beberapa suntingan sekaligus, karena N05 membuang
cek berhingga di tiga tempat: `Unit.validate`, `load_csv`, dan `BrokerSpec`. Definisi N01–N08 ditulis ulang dari
deskripsi di atas, karena salinan sebelumnya tidak di-commit. Jumlah tes yang gagal per mutan N bisa berbeda dari
tabel sebelumnya (N01, N05, N08), tetapi status tertangkap/lolos sama.

Hasil `python3 scripts/smallcap_qa/mutation_probe.py` (baseline: tes penulis gagal 0, probe QA gagal 4):

| Mutan | Tes penulis | Probe QA |
|---|---|---|
| M01 lot dibulatkan ke atas | TERTANGKAP (17) | TERTANGKAP (15) |
| M02 urutan MIN_LOT/MARGIN dibalik | TERTANGKAP (1) | TERTANGKAP (2) |
| M03 batas censored dibuang | TERTANGKAP (1) | TERTANGKAP (1) |
| M04 stop-out dinilai di harga exit | TERTANGKAP (26) | TERTANGKAP (37) |
| M05 ambang 50% tetap USD 50 | TERTANGKAP (1) | TERTANGKAP (6) |
| M06 blok menyeberang segmen | TERTANGKAP (1) | TERTANGKAP (3) |
| M07 spread dihitung dua kali di exit | TERTANGKAP (4) | TERTANGKAP (3) |
| M08 komisi satu sisi | TERTANGKAP (1) | TERTANGKAP (1) |
| M09 seed bergeser | TERTANGKAP (1) | TERTANGKAP (3) |
| M10 stress leverage diabaikan | TERTANGKAP (1) | TERTANGKAP (1) |
| M11 Wilson z = 1,645 | TERTANGKAP (1) | TERTANGKAP (11) |
| M12 gerbang sintetis dibuang | TERTANGKAP (1) | lolos |
| M13 HWM tidak dinaikkan mark terbaik | TERTANGKAP (1) | lolos |
| M14 slippage keluar tak masuk risiko | TERTANGKAP (2) | TERTANGKAP (8) |
| M15 bootstrap tidak dipangkas | TERTANGKAP (2) | TERTANGKAP (1) |
| N01 HIGH-1 bukti asal sintetis diabaikan | TERTANGKAP (2) | TERTANGKAP (1) |
| N02 HIGH-1 CLI menerima --units dengan --synthetic | TERTANGKAP (1) | TERTANGKAP (1) |
| N03 MED-1 margin kembali ke harga entry | TERTANGKAP (1) | TERTANGKAP (1) |
| N04 MED-2 stress kronologis dibuang | TERTANGKAP (3) | lolos |
| N05 MED-3 cek berhingga dibuang | TERTANGKAP (17) | TERTANGKAP (8) |
| N06 MED-4 jalur < floor tidak dihitung | TERTANGKAP (1) | lolos |
| N07 MED-5 hash unit tidak dicek | TERTANGKAP (1) | lolos |
| N08 MED-5 manifest tidak diverifikasi | TERTANGKAP (1) | lolos |

**Tertangkap: tes penulis 23/23 (sebelumnya 17/23), probe QA 17/23 (tidak berubah), gabungan 23/23 (sebelumnya
22/23).** `tests/test_smallcap.py`: 71 passed. `tests/` penuh: **529 passed, 3 xfailed**. `xauusd/` tidak diubah,
jadi parity web tidak dijalankan ulang.

Batas hasil ini:
- **Mutan M02–M13 sekarang tertangkap hanya oleh satu tes masing-masing.** Tes itu ditulis setelah mutannya
  diketahui, oleh penulis yang sama. 23/23 berarti 23 bug *yang sudah dibayangkan* tertangkap. Itu bukan bukti
  bahwa tidak ada bug lain.
- **M13:** tes mengunci tafsiran yang terdokumentasi, bukan membuktikan tafsiran itu benar. Kalau owner atau
  peninjau memilih tafsiran lain (misalnya urutan mark tidak diketahui sehingga HWM tidak dinaikkan dalam trade),
  tes ini harus diubah lewat keputusan yang tercatat, bukan diam-diam.
- **Probe QA masih melewatkan M12, M13, N04, N06, N07, N08.** Itu wilayah peninjau independen. `scripts/smallcap_qa/`
  selain `mutation_probe.py` tidak diubah, termasuk probe P4 yang gagal karena MED-2.
- Yang masih terbuka sama seperti di atas: B16, keputusan MED-4, LOW-1b vs generator, LOW-2 vs fuzz P1, dan
  LOW-3. Status simulator tidak berubah: **belum memenuhi syarat** untuk angka probabilitas profit atau risk of ruin.

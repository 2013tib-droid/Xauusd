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

_(Uji mutasi sedang berjalan; tabel ditambahkan di commit berikutnya.)_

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

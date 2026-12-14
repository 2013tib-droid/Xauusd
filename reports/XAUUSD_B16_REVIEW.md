# Review B16 — simulator akun USD 100 (RQ-01)

**Tanggal:** 8 Desember 2026. **Paket kerja:** [handoff B1/B16](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md),
bagian B16 butir 1–6. Laporan ini hanya untuk B16; B1 tidak disentuh.

## Identitas peninjau

Sesi Claude khusus review, tidak memegang engineering — **sah hanya bila owner menerimanya lewat D1.**

- Sesi ini dibuka dengan peran peninjau. Sesi ini tidak memegang engineering proyek, dan sebelum review ini tidak
  pernah menulis atau mengubah kode di repo. Pemeriksaan: tidak ada commit di riwayat mana pun yang membawa
  penanda sesi ini, dan cabang kerja dibuat dari `main` tanpa commit lain.
- Peninjau tidak mengubah `xauusd/`, `tests/`, `scripts/smallcap_qa/`, `configs/`, `web/`, log master, blocker
  matrix, checklist, atau `progres.html`. Yang ditambahkan hanya `scripts/b16_review/` dan laporan ini.
- Batasnya sama dengan yang dicatat handoff untuk QA lintas-agen: peninjau ini juga Claude, sehingga titik buta
  model yang sama tetap mungkin. Karena itu statusnya hanya "diterima owner" bila owner memilih jalur D1, bukan
  "diverifikasi independen".

## Objek yang ditinjau

| Item | Nilai | Cocok dengan pin handoff |
|---|---|---|
| Commit | `933cce5de043b2a7174465b4605703aba45b19e2` (detached, worktree terpisah) | ya |
| Tree `xauusd/smallcap/` | `55589f19a353f0a6fb791b61191ba672ad9c18b5` | ya |
| Blob `tests/test_smallcap.py` | `904dc781ed68662045bb6ccf328745496f7f115a` | ya |
| Blob `xauusd/research/replay.py` | `46cbba111be7c538ef7a845c1c57a246c6251234` | ya (hanya dicek, B1 di luar laporan ini) |
| Blob `xauusd/research/phase03c/execution.py` | `8541e82398ba1317e5f4de7b6bebeb7691520877` | ya |
| `main` saat review | `181eb18`; `xauusd/`, `tests/`, `scripts/`, `configs/` identik dengan `933cce5` | — |

sha256 berkas yang ditinjau: `simulate.py` `65a55e60…aaf`, `run.py` `6f7ff355…2c0`, `spec.py` `a52efd04…12f`,
`units.py` `6fa3f4e5…895`, `bootstrap.py` `9454ac47…ab0`, `synthetic.py` `4ae97832…5d95`, `qualification.py`
`d0342c91…4d04`, `tests/test_smallcap.py` `64a30836…67d8`, `scripts/smallcap_qa/mutation_probe.py` `58ba8a30…55f1`.

**Lingkungan** sesuai bagian Perintah handoff: Linux container cloud, **Python 3.12.3**, pin CI
`requirements-data.txt` + `jsonschema==4.26.0` + `requirements-realtime.txt` + `httpx==0.28.1` (NumPy 2.5.5,
pandas 3.1.2), `npm ci` + build `web/quantlab`, Node 22.

## Angka persis

| Perintah (di `933cce5`) | Hasil |
|---|---|
| `python -m pytest -q tests/` | **1.624 passed, 5 skipped, 3 xfailed** (16 menit 9 detik) — sama dengan handoff |
| `node web/tests/parity.mjs` | cocok: 9 kasus, 420 trade, 30.000 bar |
| `python -m pytest -q tests/test_smallcap.py scripts/smallcap_qa` | **152 passed, 4 failed** (71 tes penulis + 81 probe QA lolos; 4 probe QA gagal) — sama dengan handoff |
| `python scripts/smallcap_qa/mutation_probe.py` (apa adanya) | lihat "Mutasi": baseline tes penulis gagal 0, probe QA gagal 4 |
| `python -m xauusd.smallcap.run --synthetic --paths 2000 --out …` | jalan; label `SYNTHETIC — mekanika saja, BUKAN bukti edge/profitabilitas` di JSON dan Markdown; 12 arm, 8 dengan bootstrap; sha256 `smallcap.json` `ff383dfe…930c` |
| Probe peninjau `scripts/b16_review/` (124 kasus) | **117 passed, 7 failed** — ketujuhnya probe temuan baru (`test_NEW_*`), lihat "Temuan" |
| `python scripts/b16_review/run_mutants.py` | lihat "Mutasi" |
| `python scripts/b16_review/low2_conflict.py` | lihat butir 3 |

Laporan ini tidak memuat angka probabilitas profit atau risk of ruin, termasuk dari keluaran sintetis.

## Butir 5 — angka tangan (dikerjakan sebelum membaca `xauusd/smallcap/`)

Urutan kerja: dokumen dibaca dulu, lalu input kedua kasus diambil dari tes penulis (hanya argumen `unit(...)`,
bukan kode simulator), dihitung tangan, baru kemudian `xauusd/smallcap/` dibuka. Konvensi diambil dari dokumen:
long masuk di ask + slippage, keluar di bid − slippage; stop adalah level sisi eksekusi; risiko per lot = (jarak
fill entry ke stop + slippage keluar) × kontrak + komisi dua sisi; lot dibulatkan ke bawah.

**Long kena target** (spec ilustratif: 100 oz/lot, step 0,01, slippage 0,05, komisi 0; mid 2000, spread 0,2,
stop 1997, exit mid 2004,5, risiko 5%):
- fill entry = 2000 + 0,10 + 0,05 = 2000,15; risiko/oz = 2000,15 − 1997 + 0,05 = 3,20 → 320 per lot;
- anggaran 5% × 100 = 5,00 → 5,00 / 3,20 = 1,5625 step → **0,01 lot** (1 oz); risiko rencana 3,20%;
- fill exit = 2004,5 − 0,10 − 0,05 = 2004,35 → P&L = +4,20 → **USD 104,20**. Cocok.

**Short kena stop, dengan komisi** (komisi 3,5/lot/sisi; stop ask 2002, exit mid 2001,9, risiko 7%):
- fill entry = 2000 − 0,10 − 0,05 = 1999,85; risiko/oz = 2002 − 1999,85 + 0,05 = 2,20 → 220 + 7 = 227 per lot;
- anggaran 7,00 → 7 / 2,27 = 3,08 step → **0,03 lot** (3 oz); risiko rencana 6,81%;
- fill exit = 2001,9 + 0,10 + 0,05 = 2002,05 → −2,20 × 3 = −6,60; komisi 0,03 × 7 = 0,21 → **−6,81**
  (ekuitas 93,19). Cocok. Kerugian realisasi persis sama dengan risiko rencana, karena exit jatuh tepat di stop.

Keduanya dikunci ulang di `test_b16_mechanics.py` terhadap simulator **dan** oracle peninjau (`b16_oracle.py`).

## Butir 1 — kesetiaan ke preregistrasi dan amandemen 01

Dokumen simulator dibandingkan baris per baris dengan preregistrasi dan amandemen 01. Kolom "Nilai" menilai
tafsiran: **sah** (konsisten dan tercatat), **sah, perlu dicatat** (konsisten tetapi belum tertulis di dokumen),
atau **tidak sah / belum diputuskan**.

| # | Ketentuan sumber | Implementasi dan dokumen | Nilai |
|---|---|---|---|
| T1 | Prereg: 12 akun, fixed/adaptive × 0,5–7%, USD 100, tanpa deposit/penarikan | Sesuai (`BASE_RATES`, `POLICIES`) | sah |
| T2 | Prereg: anggaran = base rate × ekuitas likuidasi pra-entry; adaptive × 1,00 / 0,75 di [10%, 20%) / 0,50 di ≥ 20% | Sesuai; batas 10% dan 20% inklusif dikunci probe | sah |
| T3 | Prereg: HWM dari observasi yang diketahui saat sizing | **Tafsiran:** HWM dinaikkan oleh mark terbaik intra-trade lebih dulu, lalu mark terburuk, lalu exit. Mark terbaik memang sudah teramati saat sizing berikutnya. Urutan ini memperbesar DD yang dilaporkan dan memperkecil sizing adaptive. Tercatat di dokumen. | sah (konservatif) |
| T4 | Prereg: floor ke lot_step setelah stop diberi harga dengan harga sisi eksekusi dan biaya | Spread sekali, slippage masuk dan keluar, komisi dua sisi. Financing **tidak** masuk risiko rencana (LOW-3 lama). Dokumen tidak menyebut pengecualian ini. | sah untuk spread/slip/komisi; financing **belum diputuskan** (LOW-3) |
| T5 | Prereg: `undersized_policy = skip`, tidak pernah trade nol, risiko tidak dibesarkan | Sesuai; fuzz P1 dan probe peninjau | sah |
| T6 | Prereg: skip minimum-lot, margin, **blackout, exposure-cap, missing-evidence** dicatat terpisah dalam urutan evaluasi yang dibekukan; semua peluang sah masuk penyebut | Hanya `MIN_LOT`, `MARGIN`, `RUINED`. Format unit tidak bisa mewakili peluang yang di-skip karena blackout, exposure-cap, atau bukti hilang, sehingga penyebut `skip_rates` hanya unit yang diberikan. Unit `censored` dari hulu tetap **dieksekusi** dan hanya menandai jalur. Tidak tercatat di dokumen. | **tidak sah sebagai diam-diam** → MED-B (baru) |
| T7 | Prereg: margin dan stop-out pada mark bid/ask yang dapat dieksekusi, termasuk biaya tutup, di setiap event valuasi | Hanya mark terburuk dan terbaik per trade. Untuk short, margin dinilai ulang di harga mark (MED-1). Untuk long dipakai margin entry, lebih besar sehingga konservatif. Skip margin memakai mid entry (INFO-2 lama, sekarang tertulis). | sah (konservatif), tercatat |
| T8 | Prereg: stop-out mengikuti prioritas broker dan urutan event yang terselesaikan | **Tafsiran:** stop-out dieksekusi di mark terburuk. Tercatat sebagai batas v1. | sah (konservatif) |
| T9 | Prereg: 50% = ekuitas likuidasi pertama ≤ USD 50; ruin = ≤ 0 atau stop-out. Amandemen §4: ambang ikut skala modal awal | `0,5 × initial_equity`, termasuk intra-trade; ruin tetap di 0. Probe modal 1.000 dan probe intra-trade. | sah |
| T10 | Prereg: floor 30 trade tertutup per sampel evaluasi; under-floor → NOT EVALUABLE, tanpa metrik inferensial | Kronologis: sesuai. Per jalur bootstrap: lihat MED-4. NOT EVALUABLE juga menyembunyikan risiko rencana dan kerugian realisasi, yang sebenarnya deskriptif. | sah; jalur bootstrap **belum diputuskan** (MED-4, milik owner) |
| T11 | Prereg: compound kronologis **dalam fold**; reset akun baru per fold untuk skor fold dan holdout; simulasi kontinuitas lintas jendela dilaporkan terpisah, di luar seleksi/DSR/PBO/holdout | Tidak ada reset per fold. Aliran kronologis membawa ekuitas melintasi semua segmen, dan jalur bootstrap menyambung blok dari segmen berbeda dalam satu akun. Keluaran tidak dilabeli sebagai simulasi kontinuitas. Protokol v2 (`PHASE_03C_VALIDATION_PROTOCOL.md`) mewajibkan "Initialize a fresh test account". Tidak tercatat di dokumen. | **tidak sah sebagai diam-diam** → MED-A (baru) |
| T12 | Prereg: bootstrap 10.000 jalur, PCG64 seed 20261207, blok 5 trade OOS yang dieksekusi, dalam segmen kontinu | Sesuai. **Tafsiran:** sampel per arm dari trade yang dieksekusi arm itu (sah: "executed OOS trades", "per eligible arm"). Blok melingkar di dalam segmen, dan segmen < 5 unit mengulang unit (INFO-5 lama), belum tertulis di dokumen. Blok dan oracle dihitung ulang peninjau dengan loop biasa: cocok. | sah; segmen pendek **perlu dicatat** |
| T13 | Prereg: "trim each path to the observed OOS closed-trade count" | Jalur dipangkas ke jumlah *draw* = jumlah trade tertutup kronologis, lalu sizing/skip diulang sehingga trade tertutup per jalur bisa < 30. Tercatat sebagai tafsiran v1.1 di dokumen dan di `bootstrap_trim`. | **belum diputuskan** — MED-4, milik owner |
| T14 | Prereg: sizing, pembulatan, skip, biaya, stop-out diulang di tiap jalur; common random draws antar stress | Sesuai; dibuktikan dengan spy (probe P4 pengganti) dan hitung ulang oracle | sah |
| T15 | Prereg: stress spread ×1,5, slippage ×2, komisi ×1,5, leverage ×0,5, sendiri dan gabungan, pada aliran kronologis **dan** blok yang sama | Sesuai sejak MED-2; juga untuk arm NOT EVALUABLE (deskriptif) | sah |
| T16 | Prereg: kasus stress yang tak terselesaikan dilaporkan censored | **Tafsiran:** spread stress yang membuat harga tutup di mark adverse menyentuh stop pada unit non-STOP → censored. Probabilitas diberi batas bawah/atas. Tidak diberi batas: persentil ekuitas akhir/DD, dan sel ekuitas di tabel Markdown stress kronologis (LOW-C baru). Untuk unit STOP, spread yang dilebarkan menggeser fill melewati stop (lebih buruk dari kenyataan, konservatif). | sah untuk probabilitas; pelaporan sel **perlu diperbaiki** (LOW-C) |
| T17 | Prereg: Wilson untuk tiap probabilitas MC; persentil 5/50/95 | Sesuai; k = 0 dan k = n eksak (LOW-4 lama selesai) | sah |
| T18 | Prereg: laporkan distribusi jarak stop sebelum menafsirkan kelayakan | `stop_distance_usd_per_oz` = \|mid entry − stop\| (stop di sisi eksekusi, jadi termasuk ½ spread) | sah, perlu dicatat |
| T19 | Prereg: akun cent/kontrak kecil butuh bukti broker dan sensitivitas berlabel terpisah. Amandemen §1: cent jadi varian utama | Cent = `BrokerSpec` dengan `contract_size` lebih kecil. Ekuivalensi rasio berlaku hanya bila komisi/financing per lot ikut diskalakan (INFO-3 lama). Label "sensitivitas" tidak ada di keluaran, hanya `source` spec. | sah; label **perlu dicatat** |
| T20 | Amandemen §3.3: varian cent gugur bila > 20% peluang **development** ter-skip lot minimum di arm 1% | Tidak dihitung simulator; harus dari data periode development, bukan OOS | di luar simulator — INFO |
| T21 | Amandemen §4: semua anak tangga 100 → 2.000 dihitung dan dilaporkan | Didukung lewat `--initial-equity`, satu tangga per run; tidak ada perintah tangga | sah — INFO operasional |
| T22 | Dokumen "Fakta kelayakan": skip MIN_LOT 300/299/258/42 (fixed) /49 (adaptive)/0–1/0 | Direproduksi persis di `933cce5` | sah |

## Butir 2 — uji ulang HIGH-1 dan MED-1 sampai MED-5 dari spesifikasi

Semua harapan diturunkan dari dokumen dan dihitung tangan atau dengan `b16_oracle.py`, yang ditulis peninjau dari
teks dokumen. Tes penulis tidak dipakai sebagai acuan.

| Temuan | Yang diuji peninjau | Hasil | Disposisi |
|---|---|---|---|
| **HIGH-1** label SYNTHETIC untuk data apa pun | API menolak: daftar biasa berisi unit generator yang persis sama; aliran yang isinya diubah, baik dengan digest lama maupun dengan digest yang dihitung ulang; data non-generator yang dibungkus `SyntheticStream` dengan parameter generator asli; parameter generator tak dikenal. CLI menolak `--synthetic` + `--units` dan `--synthetic` + `--manifest` tanpa menulis keluaran. Label ada di JSON dan kepala Markdown, juga dengan `--initial-equity 500` dan dengan `--spec` "qualified". Keluaran sintetis tidak pernah memuat `qualification` atau "QUALIFIED INPUT". | semua lolos | **CLOSED** |
| **MED-1** margin stop-out di harga entry | Short 0,02 lot, 1:50, gap ask 2028: ekuitas 44, level di margin entry 55,00%, di margin mark 54,24%. Dengan stop-out 54,5% → stop-out (oracle dan simulator); dengan 54,0% → tidak. Long dengan bid 1972: level margin entry 55,00% vs mark 55,78%; stop-out 55,5% → stop-out (margin entry, konservatif). | lolos | **CLOSED** |
| **MED-2** aliran kronologis tak di-stress | Satu unit long (arm NOT EVALUABLE), komisi 2, 1:50. Hitung tangan base 108,32; spread 108,12; slippage 108,12; komisi 108,28; leverage dan joint skip MARGIN (margin 160 > 100), 100,00. Semua cocok. Untuk 12 arm × 5 stress, eksekusi, skip dan ekuitas akhir cocok dengan oracle. | lolos | **CLOSED WITH LIMITATIONS** — sel Markdown tidak menandai censored (LOW-C) |
| **MED-3** NaN/inf lolos | NaN, +inf, −inf di 9 kolom harga/spread unit (27 kasus); teks `nan`, `NaN`, `inf`, `-Infinity` di CSV, dengan nomor baris yang benar (36 kasus); NaN di 6 field spec JSON. Semua ditolak. | lolos | **CLOSED WITH LIMITATIONS** — pintu lain tetap terbuka: `--initial-equity nan` (LOW-B) |
| **MED-4** jalur < floor tak terlihat | Arm 2% fixed dan adaptive, 120 jalur, 6 stress: `paths_under_floor`, pangsanya, min/p50/max trade tertutup per jalur dihitung ulang dengan blok dan oracle akun peninjau. Cocok persis, dan memang ada jalur < 30. Sekalian P(kena 50%), P(ruin), p50 ekuitas akhir dan p95 DD di arm 5% adaptive cocok dengan oracle (hanya dipakai sebagai cek kesamaan, bukan dikutip). | pelaporan lolos | Pelaporan **CLOSED**; tafsiran **OPEN — keputusan owner** |
| **MED-5** QUALIFIED INPUT hanya pernyataan diri | Kontrol positif (spec qualified + manifest cocok → `QUALIFIED INPUT`). Ditolak walaupun manifest cocok: spec `qualified=False`, `source` kosong, `effective_date` kosong atau bukan ISO, unit tak dinyatakan qualified. Ditolak juga: manifest tidak ada, manifest untuk aliran lain (hash sah), manifest untuk spec lain, 10 variasi field wajib yang rusak (termasuk `reviewer_independent` `"true"` dan `1`). CLI: tanpa `--manifest` → keluar tanpa keluaran; spec JSON `qualified: true` tanpa `source` → ditolak saat dimuat; jalur end-to-end dengan CSV → `QUALIFIED INPUT`, tanpa kata SYNTHETIC. | lolos | **CLOSED WITH LIMITATIONS** — `qualified` tidak dicek bertipe boolean (LOW-A); tanggal efektif manifest dan spec tidak dicocokkan (INFO) |

### MED-4 — pilihan untuk owner (peninjau tidak memutuskan)

Faktanya: jalur dipangkas ke jumlah draw (= trade tertutup kronologis), lalu sizing dan skip diulang. Jalur yang
ekuitasnya turun lebih sering kena skip, sehingga trade tertutupnya < 30. Pilihannya:

1. **Pertahankan v1.1** (status sekarang). Probabilitas dihitung atas semua jalur, dan pangsa jalur < floor
   dilaporkan per stress. Definisinya stabil dan tidak memilih jalur menurut hasil. Kelemahannya, sebagian jalur
   tidak memenuhi floor 30 yang ditulis preregistrasi "to each applicable evaluation sample".
2. **Buang jalur < floor dari probabilitas.** Floor jadi terpenuhi per jalur, tetapi yang dibuang justru jalur
   yang banyak skip, yaitu jalur yang ekuitasnya turun. Probabilitas kerugian bisa bias **ke arah optimistis**,
   dan definisinya berubah. Butuh amandemen.
3. **Tafsirkan ulang pemangkasan**: terus ambil blok sampai jalur punya trade tertutup sebanyak yang teramati
   (bukan sebanyak draw). Ini paling dekat dengan bunyi harfiah "trim each path to the observed OOS closed-trade
   count". Tetapi jalur bisa sangat panjang atau tak berujung kalau akun terus skip, jadi perlu batas dan aturan
   censoring sendiri. Butuh amandemen dan kode baru.
4. **Gerbang tingkat arm**: kalau pangsa jalur < floor melebihi ambang yang ditetapkan sebelumnya, metrik inferensial
   bootstrap arm itu ditandai NOT EVALUABLE. Butuh amandemen dengan ambang yang dibekukan sebelum data qualified.

Apa pun pilihannya, keputusan harus dicatat dan dibekukan sebelum data qualified atau hasil OOS terlihat, sesuai
klausul amandemen preregistrasi.

## Butir 3 — empat probe QA yang masih gagal

| Probe | Penyebab yang diamati | Putusan |
|---|---|---|
| `test_qualified_path_is_self_declared` (MED-5) | `SystemExit: unrecognized arguments: --units-qualified`. Probe karakterisasi ini gagal karena flag sudah dihapus, **bukan** karena gerbang manifest. Jadi kegagalannya sendiri tidak membuktikan gerbang bekerja. | **Probe usang.** Perilaku yang benar (penolakan tanpa manifest, penerimaan dengan manifest yang cocok) dibuktikan probe pengganti `test_b16_gate.py` (`test_cli_qualified_path_end_to_end`, `test_missing_manifest_refused`, dan seterusnya). |
| `test_bootstrap_draws_only_executed_trades_and_common_draws_across_stress` (P4) | `calls[1:]` memuat 5 panggilan stress kronologis yang ditambahkan perbaikan MED-2. | **Probe usang.** Pengganti `test_p4_updated_common_draws_from_executed_trades` memisahkan panggilan menurut bentuk indeks (P = 1 vs P = jalur) dan menguji sifat yang sama: 6 stress kronologis, 6 stress bootstrap dengan indeks identik, bentuk (jalur, trade tertutup), indeks ⊆ trade yang dieksekusi (dihitung oracle), dan blok tidak menyeberang segmen. Lolos. |
| `test_spec_rejects_max_lot_below_min_lot` (LOW-2) vs fuzz P1 | Fuzz P1 membangkitkan spec `min_lot = 1,0`, `max_lot = 0,5`. Spec seperti itu tidak bisa membuka posisi apa pun, sehingga semua peluang tercatat `MIN_LOT`, seolah modalnya yang kurang. | **LOW-2 benar, fuzz P1 yang usang.** Spec yang tidak mungkin dieksekusi adalah kesalahan input, dan menyamarkannya sebagai skip lot minimum bisa menyesatkan pembacaan kelayakan di §3.2. Fuzz P1 menguji matematika sizing, dan kombinasi tak sah itu hanya kebetulan dari rentangnya. Bukti empiris (`low2_conflict.py`, perbaikan LOW-2 diterapkan di salinan sementara): probe LOW-2 FAIL → PASS, fuzz P1 asli PASS → FAIL, fuzz pengganti `test_p1_fuzz_valid_specs_only` (max_lot ≥ min_lot, 1.500 kasus, dibandingkan dengan oracle peninjau) PASS → PASS. LOW-2 tetap **OPEN**. |
| `test_stop_exit_requires_adverse_reaching_stop` (LOW-1b) | Validasi tidak menolak unit STOP yang mark adverse-nya tidak menyentuh stop. Generator sintetis sendiri melanggarnya: **58 dari 116** unit STOP default, dengan selisih tepat ±0,005 (pembulatan `stop + ½ spread` ke 2 desimal). | **Probe benar.** Kegagalannya temuan yang masih terbuka, bukan bukti perbaikan. Dampak ke angka sintetis maksimal 0,005 USD/oz per trade STOP, dua arah. LOW-1b tetap **OPEN**, dan generator perlu diperbaiki sebelum validasi itu dipasang. |

## Butir 4 — probe baru untuk M12, M13, N04, N06, N07, N08

| Mutan | Probe peninjau yang membunuhnya | Spesifikasi yang diuji |
|---|---|---|
| M12 gerbang sintetis dibuang (`if problems:` → `if False:`) | `test_unqualified_spec_refused_even_with_matching_manifest[*]`, `test_units_not_declared_qualified_refused_even_with_matching_manifest` | Tiga syarat **sekaligus**: manifest yang cocok tidak boleh menggantikan spec qualified lengkap |
| M13 HWM tidak dinaikkan mark terbaik | `test_m13_best_mark_raises_hwm_before_next_adaptive_sizing` | Hitung tangan: HWM 129,40 dari mark terbaik → DD 21,6% → sizing trade 2 = 0,01 lot (bukan 0,02); MaxDD = 30/129,40 |
| N04 stress kronologis dibuang | `test_med2_*` | Hitung tangan per stress + 12 arm × 5 stress terhadap oracle |
| N06 jalur < floor tak dihitung | `test_med4_under_floor_counts_match_independent_recount[*]` | Hitung ulang per jalur dengan blok dan oracle peninjau |
| N07 hash unit tidak dicek | `test_manifest_for_other_units_refused` | Manifest untuk aliran lain, hash heksadesimal sah |
| N08 manifest tidak diverifikasi | `test_incomplete_manifest_refused[*]`, `test_missing_manifest_refused`, `test_manifest_for_other_*` | Field wajib dan pengikatan hash |

Hasil mutasi ada di bagian berikut.

## Mutasi

**`scripts/smallcap_qa/mutation_probe.py` apa adanya** (tidak diubah; baseline: tes penulis gagal 0, probe QA
gagal 4):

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

**Tes penulis 23/23, probe QA 17/23.** Sama persis dengan tabel di laporan penyelesaian, termasuk jumlah tes
yang gagal per mutan, walaupun lingkungannya Python 3.12 (laporan penyelesaian: 3.13).

**Probe peninjau** (`scripts/b16_review/run_mutants.py`: daftar mutan dan fungsi `build`/`failures` diambil dari
`mutation_probe.py` tanpa mengubahnya, suite target = `scripts/b16_review/`, ditambah mutan R01–R09 milik
peninjau). Baseline: 7 probe gagal, semuanya probe temuan baru `test_NEW_*`, dan tidak dihitung sebagai pembunuh.

| Mutan | Probe peninjau | | Mutan | Probe peninjau |
|---|---|---|---|---|
| M01 lot dibulatkan ke atas | DIBUNUH (14) | | N01 HIGH-1 bukti asal sintetis diabaikan | DIBUNUH (4) |
| M02 urutan MIN_LOT/MARGIN dibalik | DIBUNUH (1) | | N02 HIGH-1 CLI menerima --units dengan --synthetic | DIBUNUH (2) |
| M03 batas censored dibuang | lolos | | N03 MED-1 margin kembali ke harga entry | DIBUNUH (1) |
| M04 stop-out dinilai di harga exit | DIBUNUH (21) | | **N04 MED-2 stress kronologis dibuang** | **DIBUNUH (3)** |
| M05 ambang 50% tetap USD 50 | DIBUNUH (1) | | N05 MED-3 cek berhingga dibuang | DIBUNUH (54) |
| M06 blok menyeberang segmen | DIBUNUH (4) | | **N06 MED-4 jalur < floor tidak dihitung** | **DIBUNUH (2)** |
| M07 spread dihitung dua kali di exit | DIBUNUH (8) | | **N07 MED-5 hash unit tidak dicek** | **DIBUNUH (1)** |
| M08 komisi satu sisi | DIBUNUH (2) | | **N08 MED-5 manifest tidak diverifikasi** | **DIBUNUH (13)** |
| M09 seed bergeser | DIBUNUH (3) | | R01 cek `reviewer_independent` dibuang | DIBUNUH (3) |
| M10 stress leverage diabaikan | DIBUNUH (1) | | R02 cek `effective_date` spec dibuang | DIBUNUH (2) |
| M11 Wilson z = 1,645 | lolos | | R03 long memakai margin di mark (kurang konservatif) | DIBUNUH (1) |
| **M12 gerbang sintetis dibuang** | **DIBUNUH (5)** | | R04 batas DD 10% eksklusif | DIBUNUH (1) |
| **M13 HWM tidak dinaikkan mark terbaik** | **DIBUNUH (5)** | | R05 censoring karena stress spread dibuang | DIBUNUH (1) |
| M14 slippage keluar tak masuk risiko | DIBUNUH (8) | | R06 kena 50% di mark terburuk dibuang | DIBUNUH (2) |
| M15 bootstrap tidak dipangkas | DIBUNUH (4) | | R07 stress kronologis memakai base | DIBUNUH (3) |
| | | | R08 label SYNTHETIC/QUALIFIED tertukar | DIBUNUH (5) |
| | | | R09 digest unit mengabaikan `exit_mid` | DIBUNUH (2) |

**Dibunuh probe peninjau: 30/32.** Keenam mutan yang diminta (M12, M13, N04, N06, N07, N08, dicetak tebal)
**6/6 dibunuh**. Dari 23 mutan M/N: 21/23. Mutan R peninjau: 9/9. Yang lolos hanya M03 dan M11 (lihat INFO-E).
Digabung dengan tes penulis dan probe QA, setiap mutan M/N kini tertangkap oleh setidaknya dua dari tiga suite.
Sebelumnya M12, M13, N04, N06, N07 dan N08 hanya tertangkap tes penulis, yang ditulis setelah mutannya diketahui.

Riwayat jujur: putaran pertama membunuh 27/32 (lolos M03, M05, M11, R05, R06). Tiga probe lalu ditambahkan:
censoring JSON karena stress spread, kena 50% di mark terburuk intra-trade, dan ambang 50% di modal 1.000. Putaran
kedua membunuh 29/32. M05 masih lolos karena kasus modal 1.000 juga melewati ambang di harga exit, sementara M05
hanya memutasi cek di mark terburuk. Kasusnya diganti dengan gap yang hanya melewati ambang di mark terburuk
(ekuitas terendah 425, akhir 770). Tabel di atas adalah putaran ketiga yang bersih, dengan probe final.

## Temuan

### HIGH

Tidak ada.

### MEDIUM

**MED-A (baru) — Reset akun per fold tidak ada, dan keluaran tidak dilabeli sebagai simulasi kontinuitas.**
Preregistrasi: "Compound chronologically within each fold and retain the frozen fresh-account reset for fold scoring
and holdout confirmation", dengan simulasi kontinuitas lintas jendela sebagai laporan terpisah di luar seleksi,
DSR/PBO dan holdout. Protokol v2 (§ walk-forward) juga menulis "Initialize a fresh test account". Simulator membawa
ekuitas, HWM dan status ruin melintasi semua `segment`, dan jalur bootstrap menyambung blok dari segmen berbeda
dalam satu akun. Dokumen tidak menyebut fold atau reset. Kalau segmen = fold, keluaran saat ini adalah simulasi
kontinuitas tanpa label. Kalau dipakai untuk skor fold, ini menyimpang dari protokol.
- Reproduksi: `grep -rn -i "fold\|reset\|continuity" xauusd/smallcap docs/SMALL_CAPITAL_SIMULATOR.md` kosong.
  Di `simulate.py`, `eq`/`hwm`/`alive` diinisialisasi sekali per jalur dan tidak pernah direset per segmen.
- Saran: tetapkan dan catat apakah `segment` = fold. Sediakan mode reset per fold untuk skor, beri label
  "continuity" pada mode sekarang, dan tegaskan bahwa mode itu tidak dipakai untuk seleksi atau holdout. Harus
  diputuskan sebelum jalur non-sintetis dipakai.

**MED-B (baru) — Kategori skip preregistrasi tidak lengkap, dan penyebut skip rate hanya unit yang diberikan.**
Preregistrasi meminta skip minimum-lot, margin, **blackout, exposure-cap dan missing-evidence** dicatat terpisah
dalam urutan evaluasi yang dibekukan, dengan semua peluang sah di penyebut. Simulator hanya punya `MIN_LOT`,
`MARGIN` dan `RUINED`. Format unit tidak punya cara mewakili peluang yang di-skip di hulu. Unit `censored=True`
("harga eksekusi tidak bisa dipastikan di hulu") malah **dieksekusi** dengan harga yang diberikan, lalu jalurnya
hanya ditandai censored. Ini juga yang terjadi pada §7 TRADING_PLAN (blackout berita): blackout tidak terlihat di
keluaran akun. Tidak ada yang tertulis di dokumen.
- Reproduksi: `SKIP_REASONS = ("MIN_LOT", "MARGIN", "RUINED")` di `simulate.py`; `skip_rates` dibagi `len(units)`
  di `run.chronological`.
- Saran: tambah kolom alasan skip hulu di format unit (dihitung di penyebut, tidak dieksekusi). Bekukan urutan
  evaluasi yang sama dengan protokol Phase 04. Tetapkan apakah unit "missing-evidence" di-skip atau dieksekusi
  dengan censoring. Kalau tetap seperti sekarang, catat sebagai tafsiran.

### LOW

**LOW-A (baru) — `qualified` di spec tidak dicek bertipe boolean.** `"qualified": "false"` atau `"no"` (string)
bernilai benar di Python, sehingga `qualification_problems()` kosong. Spec yang eksplisit menulis "false" lolos
syarat spec qualified. Manifest yang cocok tetap wajib, sehingga dampaknya kecil. `reviewer_independent` di manifest
sudah dicek `is True`; spec perlu perlakuan yang sama.
Reproduksi: `test_b16_gate.py::test_NEW_spec_qualified_must_be_boolean_true[false]` dan `[no]` **FAIL**.

**LOW-B (baru) — `initial_equity` tidak divalidasi.** `--initial-equity nan` diterima: ekuitas akhir NaN,
`ruin = False`, tanpa error. Ini kelas cacat MED-3 yang masuk lewat pintu lain. Nilai 0 dan negatif juga diterima,
dan menghasilkan "ruin" tanpa satu trade pun.
Reproduksi: `test_b16_mechanics.py::test_NEW_initial_equity_must_be_positive_finite[nan|0.0|-100.0]` dan
`test_NEW_cli_initial_equity_nan_rejected` **FAIL**.

**LOW-C (baru) — Tabel Markdown "Stress kronologis" tidak menandai jalur censored.** JSON menandai
`chronological_stress[...]["censored"] = true`, tetapi sel Markdown hanya menampilkan eksekusi / skip / ekuitas
akhir / SO. Ekuitas akhir dari lintasan yang tidak terselesaikan jadi terbaca seolah pasti.
Reproduksi: `test_b16_reporting.py::test_NEW_censored_chronological_stress_is_visible_in_markdown` **FAIL**
(unit long, adverse mid 1997,12, spread 0,2, stop 1997: censored hanya di spread ×1,5).

**LOW lama yang masih terbuka** (tidak diubah oleh review ini): LOW-1b (STOP tanpa adverse menyentuh stop;
generator melanggar di 58/116 unit dengan selisih ±0,005), LOW-2 (`max_lot < min_lot`; putusan di butir 3),
LOW-3 (financing di luar risiko rencana; belum diputuskan dan belum tertulis di dokumen).

### INFO

- **INFO-A.** `effective_date` manifest tidak dicocokkan dengan `effective_date` spec, dan `reviewed_at` boleh di
  masa depan. Contoh yang diterima: manifest 1999-01-01 vs spec 2031-01-01, `reviewed_at` 2099-12-31. Manifest
  memang dibatasi sebagai pengikat hash, bukan bukti independensi (sudah tertulis di dokumen).
- **INFO-B.** `units_digest` peka representasi: `entry_mid=2650` (int) dan `2650.0` (float) menghasilkan hash
  berbeda. Unit dari CSV selalu float, jadi manifest sebaiknya dibuat dari aliran yang dimuat lewat `load_csv`,
  sama seperti yang akan dipakai CLI.
- **INFO-C.** Persentil ekuitas akhir dan DD bootstrap tidak diberi batas censored. Hanya probabilitas yang diberi
  batas. Nilai titik jalur censored memakai P&L asli, yang optimistis bila stop sebenarnya tersentuh.
- **INFO-D.** Untuk unit STOP di bawah stress spread, fill exit digeser ½ × (k − 1) × spread melewati stop. Di
  kenyataan, spread lebih lebar memicu stop lebih awal di level yang sama. Arahnya konservatif.
- **INFO-E.** Probe peninjau tidak menyentuh Wilson dan batas censored (M03 dan M11 lolos dari probe peninjau).
  Keduanya dibunuh probe QA lintas-agen dan dicek ulang di laporan QA terhadap rumus referensi. Di luar enam mutan
  yang diminta.

## Disposisi

| Item | Disposisi |
|---|---|
| HIGH-1 | **CLOSED** |
| MED-1 | **CLOSED** |
| MED-2 | **CLOSED WITH LIMITATIONS** (LOW-C) |
| MED-3 | **CLOSED WITH LIMITATIONS** (LOW-B) |
| MED-4 | pelaporan **CLOSED**; tafsiran **OPEN — keputusan owner** (empat pilihan di atas) |
| MED-5 | **CLOSED WITH LIMITATIONS** (LOW-A, INFO-A; manifest tidak membuktikan independensi peninjau) |
| Butir 6 gerbang | **CLOSED WITH LIMITATIONS**: input non-sintetis tanpa spec qualified lengkap **dan** manifest yang cocok ditolak di API dan CLI, dan label SYNTHETIC tidak pernah hilang di semua jalur yang diuji. Batasnya LOW-A. |
| MED-A, MED-B (baru) | **OPEN** |
| LOW-A, LOW-B, LOW-C (baru); LOW-1b, LOW-2, LOW-3 (lama) | **OPEN** |
| **B16 secara keseluruhan** | **OPEN.** Perbaikan HIGH-1 dan MED-1 sampai MED-5 terverifikasi dari spesifikasi. B16 belum bisa ditutup karena (1) MED-A dan MED-B adalah penyimpangan dari preregistrasi yang tidak tercatat; (2) tafsiran MED-4 menunggu owner. Penutupan butuh perbaikan, atau amandemen tercatat yang menerima keduanya sebagai batas v1, ditambah keputusan MED-4. Semua itu tetap hanya sah bila owner menerima review ini lewat D1. |

Di luar lingkup dan tidak berubah: kualitas strategi, profitabilitas, data historis, kalender, spec broker
sebenarnya (B17), dan otorisasi Phase 04 (B5). Menutup B16 tidak mengotorisasi Phase 04. TRADING_PLAN §3.2 dan §8
tetap berlaku: angka sintetis bukan bukti edge, risiko 5–7% adalah skenario riset, bukan izin live, dan urutan
backtest → demo → live 0,25% → risiko penuh tidak boleh dilompati.

## Reproduksi

```bash
git worktree add --detach ../b16 933cce5de043b2a7174465b4605703aba45b19e2
# lingkungan: bagian Perintah handoff (Python 3.12, pin CI, build web/quantlab)
cd <cabang review ini>
SMALLCAP_QA_ROOT=$PWD/../b16 python -m pytest -q -p no:cacheprovider scripts/b16_review   # 117 passed, 7 failed (test_NEW_*)
python scripts/b16_review/run_mutants.py --candidate $PWD/../b16                          # tabel mutasi peninjau
python scripts/b16_review/low2_conflict.py --candidate $PWD/../b16                        # konflik LOW-2 vs fuzz P1
(cd ../b16 && python scripts/smallcap_qa/mutation_probe.py)                               # tabel mutasi QA apa adanya
```

Probe peninjau yang **gagal** di `933cce5` adalah temuan terbuka, bukan tes yang rewel. Setelah perbaikan, probe
itu seharusnya lolos **tanpa diubah**.

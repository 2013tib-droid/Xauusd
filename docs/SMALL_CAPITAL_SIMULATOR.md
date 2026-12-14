# Simulator akun USD 100 (RQ-01)

Modul `xauusd/smallcap/` mengimplementasikan mekanika akun dari
[preregistrasi small-capital](../reports/XAUUSD_SMALL_CAPITAL_PREREGISTRATION.md). Modul ini **tidak** membuat
sinyal, **tidak** mengoptimasi apa pun, dan **tidak** menilai strategi. Ia menerima aliran peluang trade yang sudah
dibekukan oleh protokol Phase 04, lalu menjawab pertanyaan akun: dengan modal USD 100 dan lot minimum 0,01, berapa
peluang yang benar-benar bisa diambil, berapa drawdown-nya, dan berapa peluang akun kehilangan 50% atau habis.

## Gerbang

- **Mode sintetis** (`--synthetic`) hanya memakai generator bawaan `synthetic.make_units`. Aliran yang dihasilkan
  membawa parameter generator dan SHA-256 isinya. `evaluate(..., synthetic=True)` membangkitkan ulang aliran dari
  parameter itu dan menolak (`PermissionError`) aliran lain, termasuk aliran yang isinya diubah. CLI menolak
  `--synthetic` bersama `--units` atau `--manifest`. Data pasar tidak bisa diberi label SYNTHETIC.
- **Jalur non-sintetis** butuh tiga hal sekaligus: spec broker `qualified: true` dengan `source` dan
  `effective_date` (tanggal ISO) terisi, flag unit qualified, dan **manifest kualifikasi** (`--manifest`) yang
  hash-nya cocok dengan aliran unit dan spec yang dipakai. Isi manifest dijelaskan di
  `xauusd/smallcap/qualification.py`: `units_sha256`, `spec_sha256`, `data_source`, `reviewer`,
  `reviewer_independent: true`, `reviewed_at`, `effective_date`, `phase04_authorization`. Manifest mengikat
  keputusan kualifikasi ke data yang persis sama. Manifest **tidak** membuktikan bahwa peninjaunya benar-benar
  independen; itu tetap tanggung jawab owner. Saat ini belum ada manifest yang sah.
- Output mode sintetis selalu berlabel `SYNTHETIC — mekanika saja, BUKAN bukti edge/profitabilitas`. Angka
  pertumbuhan dari data sintetis hanya mencerminkan asumsi generatornya (misalnya win rate 60%, RR 1,5), bukan pasar.
- Risiko 5% dan 7% adalah skenario riset, bukan izin live. TRADING_PLAN §3.2 dan §8 tetap berlaku.

## Apa yang dimodelkan

| Aspek | Aturan (sesuai preregistrasi) |
|---|---|
| Akun | 12 akun: fixed dan adaptive × 0,5/1/2/3/5/7%. Modal awal USD 100, tanpa deposit/penarikan. |
| Sizing | Anggaran = base rate × ekuitas likuidasi pra-entry; adaptive × multiplier 1,00 (DD < 10%), 0,75 (10–<20%), 0,50 (≥ 20%) dari high-water mark yang diketahui saat sizing. |
| Risiko per lot | Harga eksekusi entry (mid ± ½ spread + slippage) sampai level stop, ditambah slippage keluar dan komisi dua sisi. Lot dibulatkan **ke bawah** ke `lot_step`. |
| Lot minimum | Di bawah minimum → skip `MIN_LOT`. Tidak pernah dihitung sebagai trade nol, dan risiko tidak dibesarkan. |
| Margin | Margin dibutuhkan (di harga mid entry) > ekuitas pra-entry → skip `MARGIN`. |
| Skip hulu | Peluang yang di-skip protokol Phase 04 sebelum sampai ke akun dibawa sebagai unit dengan `skip_reason` ∈ {`BLACKOUT`, `EXPOSURE_CAP`, `MISSING_EVIDENCE`}. Unit itu masuk penyebut `skip_rates`, **tidak pernah dieksekusi**, dan tidak mengubah ekuitas, HWM, atau streak. Dilaporkan per alasan di `upstream_skips` (kunci `skips` tetap `MIN_LOT`/`MARGIN`/`RUINED`). Lihat "Skip hulu dan urutannya". |
| Stop-out | Mark terburuk yang teramati dinilai pada harga tutup eksekusi termasuk biaya. Margin level dihitung dengan margin yang **dinilai ulang di harga mark itu**: untuk short, mark adverse > entry sehingga margin membesar; untuk long dipakai margin entry (lebih besar, jadi konservatif). Margin level ≤ `stop_out_level` atau ekuitas ≤ 0 → likuidasi paksa di mark itu (konservatif). Akun berhenti; peluang sesudahnya dicatat `RUINED`. |
| 50% dan ruin | Kena 50% = ekuitas likuidasi pertama ≤ USD 50, termasuk di tengah trade. Ruin = stop-out atau ekuitas ≤ 0. |
| Streak | Rentetan trade bersih negatif; trade flat (\|P&L\| < 1e-9) memutus rentetan. |
| Under-floor | < 30 trade tertutup → `NOT EVALUABLE`, tanpa metrik inferensial. |
| Bootstrap | Circular moving-block, blok 5, NumPy PCG64 seed 20261207, 10.000 jalur. Blok tidak menyeberang segmen OOS. Sampel diambil dari trade yang **dieksekusi** arm itu dan dipangkas ke jumlahnya. Sizing, pembulatan, skip, biaya dan stop-out diulang di tiap jalur. |
| Floor per jalur | Karena sizing dan skip diulang, trade tertutup per jalur bisa < 30. Per stress dilaporkan `closed_trades_per_path` (min, p5, p50, p95, max), `paths_under_floor` dan `share_paths_under_floor`. **Tafsiran v1.1, diputuskan owner 9 Desember 2026: v1.1 dipertahankan.** Probabilitas dihitung atas semua jalur. Ini bukan perubahan definisi, jadi tidak butuh amandemen. |
| Stress | spread ×1,5, slippage ×2, komisi ×1,5, leverage ×0,5, masing-masing dan gabungan. Diterapkan pada **aliran kronologis** (`chronological_stress`, deskriptif, juga untuk arm NOT EVALUABLE) **dan** pada jalur bootstrap dengan indeks jalur yang sama (common random draws). |
| Censoring | Kalau spread yang dilebarkan membuat mark adverse menyentuh stop pada trade yang aslinya bukan STOP, lintasan itu tidak bisa diselesaikan, jadi ditandai censored. Probabilitas dilaporkan bersama batas bawah/atas yang menghitung jalur censored sebagai kena **dan** tidak kena. |
| Interval | Wilson 95% untuk setiap probabilitas Monte Carlo; persentil 5/50/95 untuk ekuitas akhir, drawdown, streak. |
| Fold | Lihat "Skor per fold dan simulasi kontinuitas". Angka penilaian = `fold_scoring` (akun baru per fold). |

## Skor per fold dan simulasi kontinuitas (MED-A)

Preregistrasi: "Compound chronologically within each fold and retain the frozen fresh-account reset for fold
scoring and holdout confirmation". Simulasi kontinuitas lintas jendela dilaporkan terpisah dan tidak dipakai untuk
seleksi, DSR/PBO, atau holdout. Protokol validasi: "Initialize a fresh test account".

- **Penanda fold.** Kolom unit `fold` (bilangan bulat ≥ 0, non-menurun). Dipilih kolom baru, bukan `segment = fold`,
  karena satu fold bisa memuat lebih dari satu segmen OOS kontinu. `segment` harus bersarang di dalam fold:
  segmen yang menyeberang batas fold ditolak. Blok bootstrap tidak menyeberang `segment`, sehingga juga tidak
  menyeberang fold. CSV tanpa kolom `fold` ditolak (tidak diam-diam dianggap satu fold). Di API Python, default
  `fold = 0` berarti seluruh aliran satu fold.
- **Skor per fold (`arms[*].fold_scoring`, angka penilaian).** Di awal tiap fold, ekuitas, HWM, status
  ruin/stop-out, dan streak kembali ke `initial_equity`. Floor 30 trade tertutup berlaku per fold: fold di bawah
  floor berstatus `NOT EVALUABLE`. Bootstrap per fold hanya mengambil trade yang dieksekusi di fold itu, sehingga
  satu jalur tidak pernah membawa ekuitas dari fold lain. Stress kronologis juga per fold.
- **Agregasi lintas fold: tidak dihitung.** Preregistrasi tidak menyebut cara menggabungkan probabilitas fold. Yang
  diberikan hanya `fold_summary`, berisi jumlah deskriptif (fold dievaluasi/tidak, peluang, eksekusi, skip, fold
  dengan stop-out atau kena 50%). `cross_fold_probability` berbunyi "TIDAK DIHITUNG". Aturannya menunggu keputusan
  owner dan harus dibekukan sebelum ada data qualified.
- **Simulasi kontinuitas (`arms[*].chronological`, `chronological_stress`, `bootstrap`; `simulation:
  "continuity"`).** Ekuitas dibawa melintasi fold. Di celah embargo tidak ada trade, karena aliran hanya memuat
  unit jendela uji. Embargo ditegakkan di hulu saat fold dibangun, dan di sini tercermin sebagai jeda waktu antar
  fold. Label `continuity` muncul di JSON dan Markdown, bersama teks bahwa simulasi ini tidak dipakai untuk
  seleksi, DSR/PBO, atau holdout. Kunci tingkat atas ini dipertahankan agar konsumen dan probe lama tetap membaca
  struktur yang sama.
- Kalau hanya ada satu fold, akun baru di awal fold sama dengan akun kontinuitas, sehingga kedua hasil identik.

## Skip hulu dan urutannya (MED-B)

Preregistrasi meminta skip minimum-lot, margin, blackout, exposure-cap dan missing-evidence dicatat terpisah "in
the frozen evaluation order", dengan semua peluang sinyal sah di penyebut.

- **Sumber urutan.** Dokumen Phase 03C tidak menulis urutan ini sebagai daftar. Urutan yang dibekukan ada di kode
  Phase 03C: `xauusd/research/phase03c/execution.py` (quote entry hilang → `ENTRY_QUOTE_MISSING`, posisi masih
  terbuka → `POSITION_RESERVED_AT_QUOTE`, pasar tutup) lalu `RiskGate.plan` di `xauusd/research/risk.py`
  (`ATR_UNAVAILABLE`, `INVALID_QUOTE`, spread, `POSITION_LIMIT`, `NEWS_BLACKOUT`/`NEWS_UNAVAILABLE`, ekuitas,
  bracket, lalu lot minimum). Protokol mengeluarkan **satu** alasan per peluang, yaitu alasan pertama menurut
  urutan itu. Simulator mencatat alasan itu apa adanya.
- **Pemetaan ke kategori preregistrasi (tafsiran, perlu konfirmasi owner).** `NEWS_BLACKOUT` → `BLACKOUT`.
  `POSITION_RESERVED_AT_QUOTE`, `POSITION_LIMIT` → `EXPOSURE_CAP`. `ENTRY_QUOTE_MISSING`, `INVALID_QUOTE`,
  `ATR_UNAVAILABLE`, `NEWS_UNAVAILABLE` → `MISSING_EVIDENCE`. Alasan 03C lain (`SPREAD_ATR_LIMIT`,
  `MARKET_CLOSED_ENTRY`, `SESSION_EXPIRED`, `SUPERSEDED`, `INVALID_BRACKET`) **belum dipetakan**. Simulator menolak
  alasan yang tidak dikenal, jadi aliran yang memuatnya tidak bisa dijalankan sampai owner memutuskan.
- **Urutan di akun.** Skip hulu dicatat lebih dulu (ditentukan protokol, lepas dari keadaan akun), lalu `RUINED`,
  `MIN_LOT`, `MARGIN`. Contoh: peluang blackout sesudah akun ruin dicatat `BLACKOUT`, bukan `RUINED`.
- **Format unit skip.** `skip_reason` terisi, `exit_reason = "SKIPPED"`, `closed = opened`, `nights = 0`,
  `censored = false`. Harga eksekusi (`exit_*`, `adverse_*`, `favorable_*`) wajib kosong (CSV: sel kosong;
  Python: NaN). Harga sinyal (`entry_mid`, `entry_spread`, `stop`) diisi semua atau dikosongkan semua. Unit skip
  boleh jatuh di dalam posisi yang sedang terbuka (misalnya `EXPOSURE_CAP`), tetapi tetap harus urut menurut
  `opened`. `simulate()` menolak unit skip. Pemisahannya dilakukan `run.chronological`.
- **Arti `censored = true` (diputuskan: tetap dieksekusi).** Unit censored tetap dieksekusi dengan harga yang
  diberikan, dan jalurnya ditandai censored. Batas probabilitas menghitung jalur censored sebagai kena **dan**
  tidak kena. Opsi lain, memperlakukannya sebagai `MISSING_EVIDENCE`, ditolak karena bisa lebih optimistis:
  trade yang mungkin rugi besar akan hilang dari akun. Preregistrasi meminta censored fill **dilaporkan**, bukan
  dibuang. Peluang yang sama sekali tidak punya bukti fill (tidak ada trade di aliran Phase 04) adalah
  `MISSING_EVIDENCE`. Penolakan input harga yang tidak qualified ("block further evaluation") ditangani gerbang
  manifest, bukan per unit.

## Batas yang disengaja (v1)

- `positions = 1` mengikuti konfigurasi Phase 03C v2. Unit yang tumpang-tindih ditolak, tidak diproses diam-diam.
- Urutan intra-trade hanya diwakili mark terburuk dan terbaik. HWM dinaikkan dulu oleh mark terbaik sebelum mark
  terburuk, sehingga drawdown MTM yang dilaporkan bisa lebih besar dari kenyataan, tidak pernah lebih kecil.
- Stop-out dieksekusi di mark terburuk. Broker sungguhan bisa melikuidasi lebih awal di harga yang lebih baik.
- Financing tidak masuk risiko rencana (LOW-3). Ini belum diputuskan dan sengaja tidak diubah sampai ada keputusan
  tafsiran yang tercatat.
- Financing = malam × tarif per lot. Swap rabu tiga kali dan tarif bertanggal harus dimasukkan lewat `nights`
  per unit sampai ada spec broker yang qualified.
- Bootstrap mengukur risiko urutan **bersyarat** pada trade yang dieksekusi. Peluang yang di-skip di urutan asli
  tidak direkonstruksi.

## Format unit

CSV dengan kolom: `segment, opened, closed, side, entry_mid, entry_spread, stop, exit_mid, exit_spread,
exit_reason, adverse_mid, adverse_spread, favorable_mid, favorable_spread, nights, censored, fold, skip_reason`.
Semua kolom wajib ada. `stop` adalah level pada sisi eksekusi: bid untuk long, ask untuk short. Unit
`exit_reason = STOP` harus punya harga tutup terburuk (bid long / ask short di `adverse_mid`) yang menyentuh stop
(LOW-1b). Validasi menolak harga atau spread yang bukan angka berhingga
(NaN/inf, termasuk teks `nan`/`inf` di CSV, dengan nomor barisnya), stop di sisi yang salah, stop yang sudah
tersentuh harga tutup saat entry, `nights` negatif, mark adverse yang lebih baik dari entry/exit, waktu yang
mundur, dan unit yang tumpang-tindih. Spec broker dengan nilai bukan angka berhingga, atau dengan
`max_lot < min_lot` (LOW-2), juga ditolak. `qualified` hanya sah bila boolean `true`; string seperti `"false"` atau
`"no"` tidak dianggap qualified, dan `BrokerSpec.load` menolaknya (LOW-A). `initial_equity` harus angka berhingga
> 0, baik di API maupun CLI (LOW-B).

## Akun cent dan tangga modal (amandemen 01)

Keputusan owner 7 Desember 2026: varian utama memakai akun cent/micro; kalau tidak bisa, modal dinaikkan menurut
tangga 100 → 250 → 500 → 1.000 → 2.000. Lihat [amandemen 01](../reports/XAUUSD_SMALL_CAPITAL_PREREG_AMENDMENT_01.md).
Di simulator, akun cent hanyalah `BrokerSpec` dengan `contract_size` lebih kecil, dan modal awal diatur lewat
`--initial-equity`. Ambang 50% dan "di atas modal awal" ikut diskalakan. Tes
`test_smaller_contract_equals_larger_capital` mengunci ekuivalensinya: USD 100 dengan 10 oz/lot setara (dalam rasio)
dengan USD 1.000 dengan 100 oz/lot. `required_equity()` menghitung modal minimum untuk satu jarak stop.

## Menjalankan

```bash
python3 -m xauusd.smallcap.run --synthetic --paths 2000 --out /tmp/smallcap   # mekanika saja
python3 -m xauusd.smallcap.run --synthetic --initial-equity 500 --out /tmp/smallcap500
# jalur qualified (belum bisa dipakai: belum ada manifest yang sah)
python3 -m xauusd.smallcap.run --units units.csv --spec spec.json --manifest manifest.json --out <dir>
python3 -m pytest tests/test_smallcap.py -q
```

Spec broker: `configs/smallcap_spec.illustrative.json` hanya ilustrasi (asumsi tabel preregistrasi). Spec asli
diambil owner dengan `tools/owner/export_mt5_symbol_spec.py` (baca saja). Komisi, slippage dan financing harus
dilengkapi dari dokumen broker. Spec dengan nilai `None` ditolak.

## Profil akun Standard dan Micro (v1.26)

Simulator tidak mengenal "jenis akun": Standard dan Micro hanyalah dua `BrokerSpec` berbeda (ukuran kontrak, lot
minimum, step, leverage, stop-out, biaya). Yang ditambahkan di v1.26 adalah jalur bukti untuk kedua spec itu:

- **Exporter** `tools/owner/export_mt5_symbol_spec.py` kini menemukan simbol bersufiks XM (`GOLD.i#` di Ultra Low,
  `GOLDmicro` di Micro) lewat `symbols_get`, menerima `--symbol` berulang, dan `--all` untuk mengekspor setiap
  simbol emas yang terlihat ke berkas terpisah. Setiap export membawa `checks`: `ACCOUNT_CURRENCY_NOT_USD:USC`
  (akun cent; simulator menghitung dalam USD), `TICK_VALUE_MISMATCH`, `MARGIN_MODEL_MISMATCH` (margin terminal
  `order_calc_margin` berbeda > 1% dari model simulator `lot × kontrak × harga ÷ leverage`), `STOP_OUT_NOT_PERCENT`,
  dan `*_UNCHECKED` bila datanya tidak ada. Kode cek yang tidak kosong harus diselesaikan peninjau sebelum spec
  boleh `qualified`.
- **Profil** di `configs/smallcap_profiles/`: `xm_ultra_low_standard_gold_i.reported.json` berisi angka yang
  *dilaporkan* owner (kontrak 100, min 0,01, step 0,001, maks 50, leverage 1:1000; stop-out dan biaya `null`), dan
  `xm_micro_goldmicro.template.json` semuanya `null`. Keduanya `qualified: false` dan ditolak `BrokerSpec.load`
  karena ada `null`: profil ini tidak bisa masuk simulator sampai diganti hasil export yang dilengkapi biaya.
  Kunci berawalan `_` adalah anotasi dan tidak ikut digest spec.
- **Kelayakan modal** (aritmetika spec, bukan backtest):

```bash
python3 -m xauusd.smallcap.kelayakan \
    --profile configs/smallcap_profiles/xm_ultra_low_standard_gold_i.reported.json \
    --profile configs/smallcap_profiles/xm_micro_goldmicro.template.json \
    --equity 100 --stop 12 --stop 21 --round-trip-cost 0.30 --price 3750
```

  Untuk setiap base rate 0,5–7% dan jarak stop, alat ini memberi lot yang muat (dibulatkan ke bawah ke `lot_step`,
  sama dengan `simulate`), status lot minimum, modal minimum (`spec.required_equity`), anak tangga modal amandemen
  01 terkecil yang lolos, dan margin di harga `--price`. Field `null` membuat hitungan yang bergantung padanya
  berstatus TIDAK DAPAT DIHITUNG, tidak pernah diisi tebakan. Dengan profil Standard yang dilaporkan owner, hasilnya
  mereproduksi tabel amandemen 01: di USD 100 tidak ada arm 0,5–7% yang memuat 0,01 lot untuk SL 12–21.
  Step 0,001 tidak menolong di bawah lot minimum; ia hanya memperhalus ukuran di atas 0,01 lot.

  **Sejak v1.57 (Q22-F1)** setiap baris membawa `cost_basis` dan `verdict` fail-closed:
  `TOLAK_MIN_LOT` (pasti, karena biaya yang belum diketahui tidak negatif), `TOLAK_MARGIN`,
  `TOLAK_STOP_OUT` (margin level sesudah rugi SL `<=` `stop_out_level`), `BERSYARAT` (lolos tetapi ada komisi,
  slippage, margin atau stop-out yang belum bisa dicek; lihat `pending`) dan `LAYAK_ARITMETIKA` (semua diketahui
  dan semua cek lolos; tetap bukan kualifikasi atau izin). Baris yang lolos juga memuat
  `max_commission_per_side_for_min_lot`, `breakeven_win_rate` pada `--rr` (default 1,5, §5) dan flag stop-out pada
  leverage ×0,5. Profil Standard yang dipakai sekarang adalah
  `configs/smallcap_profiles/xm_standard_gold.export_20261211.json` (ekspor MT5 owner 11 Des, simbol `GOLD`):

```bash
python3 -m xauusd.smallcap.kelayakan \
    --profile configs/smallcap_profiles/xm_standard_gold.export_20261211.json \
    --equity 100 --round-trip-cost 0.55 --price 3718
```

  Hasil di USD 100: 12/12 `TOLAK_MIN_LOT` (SL 12/21, rate 0,5–7%). Jurnal forward dapat diaudit terhadap spek lot
  yang sama lewat `forward.audit(..., spek_lot={"min_lot": .., "lot_step": .., "max_lot": ..})`.

## Fakta kelayakan yang tidak bergantung pada edge

Dengan spec ilustratif dan jarak stop sintetis sekitar N(3, 1) USD/oz, jumlah peluang yang di-skip karena lot
minimum dari 300 peluang adalah: 0,5% → 300, 1% → 299, 2% → 258, 3% → 42 (fixed) / 48 (adaptive), 5% → 0–1,
7% → 0. (Generator v2, sesudah perbaikan LOW-1b. Di v1 angka 3% adaptive adalah 49. Exit STOP sintetis kini
dibulatkan sehingga pasti menyentuh stop, sehingga drawdown dan sizing adaptive ikut bergeser.) Angka ini hanya bergantung pada jarak stop dan spec, bukan pada kualitas strategi. Pola ini
sejalan dengan TRADING_PLAN §3.2: di USD 100, arm 0,5–1% praktis tidak bisa bertransaksi dengan stop XAUUSD yang
lazim. Distribusi stop yang sebenarnya baru diketahui setelah data qualified.

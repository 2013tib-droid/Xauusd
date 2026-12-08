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
| Stop-out | Mark terburuk yang teramati dinilai pada harga tutup eksekusi termasuk biaya. Margin level dihitung dengan margin yang **dinilai ulang di harga mark itu**: untuk short, mark adverse > entry sehingga margin membesar; untuk long dipakai margin entry (lebih besar, jadi konservatif). Margin level ≤ `stop_out_level` atau ekuitas ≤ 0 → likuidasi paksa di mark itu (konservatif). Akun berhenti; peluang sesudahnya dicatat `RUINED`. |
| 50% dan ruin | Kena 50% = ekuitas likuidasi pertama ≤ USD 50, termasuk di tengah trade. Ruin = stop-out atau ekuitas ≤ 0. |
| Streak | Rentetan trade bersih negatif; trade flat (\|P&L\| < 1e-9) memutus rentetan. |
| Under-floor | < 30 trade tertutup → `NOT EVALUABLE`, tanpa metrik inferensial. |
| Bootstrap | Circular moving-block, blok 5, NumPy PCG64 seed 20261207, 10.000 jalur. Blok tidak menyeberang segmen OOS. Sampel diambil dari trade yang **dieksekusi** arm itu dan dipangkas ke jumlahnya. Sizing, pembulatan, skip, biaya dan stop-out diulang di tiap jalur. |
| Floor per jalur | Karena sizing dan skip diulang, trade tertutup per jalur bisa < 30. Per stress dilaporkan `closed_trades_per_path` (min, p5, p50, p95, max), `paths_under_floor` dan `share_paths_under_floor`. **Tafsiran v1.1, belum diputuskan owner:** probabilitas tetap dihitung atas semua jalur. Mengecualikan jalur < floor mengubah definisi probabilitas, jadi perlu amandemen preregistrasi. |
| Stress | spread ×1,5, slippage ×2, komisi ×1,5, leverage ×0,5, masing-masing dan gabungan. Diterapkan pada **aliran kronologis** (`chronological_stress`, deskriptif, juga untuk arm NOT EVALUABLE) **dan** pada jalur bootstrap dengan indeks jalur yang sama (common random draws). |
| Censoring | Kalau spread yang dilebarkan membuat mark adverse menyentuh stop pada trade yang aslinya bukan STOP, lintasan itu tidak bisa diselesaikan, jadi ditandai censored. Probabilitas dilaporkan bersama batas bawah/atas yang menghitung jalur censored sebagai kena **dan** tidak kena. |
| Interval | Wilson 95% untuk setiap probabilitas Monte Carlo; persentil 5/50/95 untuk ekuitas akhir, drawdown, streak. |

## Batas yang disengaja (v1)

- `positions = 1` mengikuti konfigurasi Phase 03C v2. Unit yang tumpang-tindih ditolak, tidak diproses diam-diam.
- Urutan intra-trade hanya diwakili mark terburuk dan terbaik. HWM dinaikkan dulu oleh mark terbaik sebelum mark
  terburuk, sehingga drawdown MTM yang dilaporkan bisa lebih besar dari kenyataan, tidak pernah lebih kecil.
- Stop-out dieksekusi di mark terburuk. Broker sungguhan bisa melikuidasi lebih awal di harga yang lebih baik.
- Financing = malam × tarif per lot. Swap rabu tiga kali dan tarif bertanggal harus dimasukkan lewat `nights`
  per unit sampai ada spec broker yang qualified.
- Bootstrap mengukur risiko urutan **bersyarat** pada trade yang dieksekusi. Peluang yang di-skip di urutan asli
  tidak direkonstruksi.

## Format unit

CSV dengan kolom: `segment, opened, closed, side, entry_mid, entry_spread, stop, exit_mid, exit_spread,
exit_reason, adverse_mid, adverse_spread, favorable_mid, favorable_spread, nights, censored`. `stop` adalah level
pada sisi eksekusi: bid untuk long, ask untuk short. Validasi menolak harga atau spread yang bukan angka berhingga
(NaN/inf, termasuk teks `nan`/`inf` di CSV, dengan nomor barisnya), stop di sisi yang salah, stop yang sudah
tersentuh harga tutup saat entry, `nights` negatif, mark adverse yang lebih baik dari entry/exit, waktu yang
mundur, dan unit yang tumpang-tindih. Spec broker dengan nilai bukan angka berhingga juga ditolak.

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

## Fakta kelayakan yang tidak bergantung pada edge

Dengan spec ilustratif dan jarak stop sintetis sekitar N(3, 1) USD/oz, jumlah peluang yang di-skip karena lot
minimum dari 300 peluang adalah: 0,5% → 300, 1% → 299, 2% → 258, 3% → 42 (fixed) / 49 (adaptive), 5% → 0–1,
7% → 0. Angka ini hanya bergantung pada jarak stop dan spec, bukan pada kualitas strategi. Pola ini
sejalan dengan TRADING_PLAN §3.2: di USD 100, arm 0,5–1% praktis tidak bisa bertransaksi dengan stop XAUUSD yang
lazim. Distribusi stop yang sebenarnya baru diketahui setelah data qualified.

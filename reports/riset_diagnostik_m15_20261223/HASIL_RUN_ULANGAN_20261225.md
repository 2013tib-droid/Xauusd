# Hasil ulangan backtest diagnostik GOLD M15 2020–2022 (percobaan kedua)

Tanggal: 25 Des 2026 · Run: **satu kali**, 00:58Z · Dasar: [lembar rencana](LEMBAR_RENCANA_RUN_ULANGAN.md) ·
[izin owner di #214](https://github.com/2013tib-droid/Xauusd/pull/214#issuecomment-8051479787)

**Hasil: ketiga strategi GAGAL §5 di `biaya_stress`.** Tidak ada yang berstatus kandidat. Ini dicatat apa adanya
sebagai percobaan kedua di data yang sama dengan [#208](LAPORAN_IQA_DIAGNOSTIK_M15_2020_2022.md). Tidak ada run
kedua, tidak ada perubahan parameter, dan tidak ada pemilihan hasil.

## 1. Penilaian dari `biaya_stress`

| Strategi | Trade (≥ 200) | PF (≥ 1,3) | Max DD (≤ 15%) | Expectancy (> 0,15R) | Verdict |
|---|---|---|---|---|---|
| breakout | 49 ✗ | 0,47 ✗ | 7,2% ✓ | −0,201R ✗ | **GAGAL** |
| trend | 152 ✗ | 0,50 ✗ | 19,7% ✗ | −0,282R ✗ | **GAGAL** |
| smc | 51 ✗ | 0,39 ✗ | 11,0% ✓ | −0,262R ✗ | **GAGAL** |

## 2. Skenario `base` (dilaporkan saja)

| Strategi | Trade | PF | Max DD | Expectancy |
|---|---|---|---|---|
| breakout | 52 | 0,59 | 5,7% | −0,138R |
| trend | 189 | 0,72 | 15,0% | −0,122R |
| smc | 59 | 0,52 | 10,2% | −0,193R |

## 3. Setup yang dilewati

Setiap setup dihitung sekali, menurut penyebab pertama yang kena (gap, lalu RR, lalu lot minimum).

| Skenario | Strategi | Gap > 0,3 × ATR | RR < 1,5 | Lot minimum | Partial terhalang lot minimum |
|---|---|---|---|---|---|
| base | breakout | 0 | 0 | 15 | 9 |
| base | trend | 2 | 0 | 180 | 39 |
| base | smc | 0 | 3 | 41 | 7 |
| biaya_stress | breakout | 0 | 0 | 18 | 7 |
| biaya_stress | trend | 2 | 0 | 235 | 36 |
| biaya_stress | smc | 0 | 6 | 47 | 6 |

Lot minimum 0,01 dengan equity 1000 dan risiko 1% adalah penyaring terbesar: di trend `biaya_stress` ada 235 setup
yang dilewati karena lot minimum, lebih banyak daripada trade yang diambil (152). Batas gap hanya melewatkan 2 setup.

## 4. Pemeriksaan

| Pemeriksaan | Hasil |
|---|---|
| Run belum pernah dijalankan | `hasil_ulangan` belum ada, tidak ada komentar run di #214 dan tidak ada entri di log |
| SHA run | `e2d5946a3e993f9e1876d73a78a31434badd93a1`, worktree bersih `C:\QuantLab\riset\wt-ulangan` |
| `git diff --stat 7480bf9 e2d5946 -- xauusd/` | kosong |
| SHA-256 data | `fbfe01db…f9f8`, 4.421.828 byte, cocok |
| SHA-256 manifest #208 | `775e086d…92b3`, cocok |
| Lingkungan | venv yang sama dengan #208: Python 3.12.10, pandas 3.1.2, numpy 2.5.5 |
| cekdata | BOLEH LANJUT, 70905 baris, tidak ada yang dibuang |
| Jendela | 2020-01-02 07:00Z sampai 2022-12-30 21:45Z, tidak mencapai 2023 |
| Exit code | 0 (SELESAI_DIAGNOSTIK) |
| `xauusd_dirty` | `false` |
| smc terhadap #208 | **IDENTIK** di kedua skenario |
| `--verify` | REPRODUKSI: COCOK (tidak menulis berkas) |
| Digest hasil | `12a5ddb07f6e0019d776871899d479306f076615618240fd258225789ee8eec7` |
| SHA-256 manifest ulangan | `e41f050bd93e30f4d14fb69e0e34f4ab3dcfba68ab6c3df124f801225798cc22` |

Manifest, ringkasan dan log run tetap privat di `C:\QuantLab\riset\hasil_ulangan` dan
`C:\QuantLab\riset\run_ulangan_20261225.log`, dan tidak di-commit.

## 5. Perintah, `request` dan `config` dicocokkan dengan lembar §3

Ditambahkan 25 Des 2026 untuk TRADING_PLAN §8 langkah 1, supaya reviewer bisa mencocokkan parameter run dengan
[lembar §3](LEMBAR_RENCANA_RUN_ULANGAN.md#3-yang-dikunci). Sumbernya hanya dua berkas privat: manifest
(SHA-256 `e41f050bd93e30f4d14fb69e0e34f4ab3dcfba68ab6c3df124f801225798cc22`, diperiksa ulang 25 Des sebelum dibaca,
masih sama) dan log run. Diagnostik tidak dijalankan lagi, termasuk `--verify`.

**Hasil pencocokan: COCOK.** Semua butir §3 yang tercatat di manifest sama dengan lembar. Satu butir butuh
pembacaan kode, yaitu RR minimum (lihat 5.3).

### 5.1 Perintah

Argumen baris perintah tidak direkam verbatim, baik di log maupun di manifest. Perintah di bawah ini adalah
perintah di [lembar §4](LEMBAR_RENCANA_RUN_ULANGAN.md#4-perintah). Setiap argumennya dipatok oleh catatan run:

```powershell
# dari C:\QuantLab\riset\wt-ulangan, HEAD e2d5946a3e993f9e1876d73a78a31434badd93a1, worktree bersih
python -m xauusd.diagnostik --data C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv --source-tz Europe/Athens --out C:\QuantLab\riset\hasil_ulangan
```

| Argumen | Bukti di catatan run |
|---|---|
| `--data` | manifest `input.path_name` = `XAUUSD_M15_2020_2022_vps.csv`, `sha256` = `fbfe01db…f9f8`, `bytes` = 4421828. Folder induknya tidak direkam. |
| `--source-tz Europe/Athens` | manifest `input.source_tz`; log baris 4 |
| `--out C:\QuantLab\riset\hasil_ulangan` | log baris 41: `Manifest: C:\QuantLab\riset\hasil_ulangan\manifest.json` |
| Tanpa `--until`, `--since`, `--equity`, `--risk`, `--timeframe`, `--strategy` | Nilai di `request` sama dengan default `argparse` di `xauusd/diagnostik.py` pada `e2d5946`: `2023-01-01`, kosong, 1000, 1, 15, `all` |
| Tanpa `--now` | `request.now` = `2026-12-25`, yaitu tanggal UTC hari run. Tanpa `--now`, kode memakai tanggal hari itu. |

### 5.2 `request`, salinan dari manifest

```json
{"until": "2023-01-01", "since": null, "equity": 1000.0, "risk": 1.0,
 "timeframe": 15, "strategies": "all", "now": "2026-12-25"}
```

### 5.3 `config` dibandingkan dengan lembar §3

Nilai di kolom `base` dan `biaya_stress` disalin dari `results.<skenario>.config` di manifest.

| Lembar §3 | Kunci manifest | `base` | `biaya_stress` | Lembar | Cocok |
|---|---|---|---|---|---|
| SHA run | `code.git_commit` | `e2d5946a3e993f9e1876d73a78a31434badd93a1` | sama | `e2d5946a…93a1` | ✓ |
| Worktree bersih | `code.xauusd_dirty` | `false` | sama | bersih | ✓ |
| Data | `input.path_name`, `input.bytes`, `window.bars` | `XAUUSD_M15_2020_2022_vps.csv`, 4421828, 70905 | sama | sama | ✓ |
| SHA-256 data | `input.sha256` | `fbfe01db9928cd26e9f5b1d7f8ec78f918941dd96a677ca62a7812a2bccbf9f8` | sama | sama | ✓ |
| Zona | `input.source_tz` | `Europe/Athens` | sama | `Europe/Athens` | ✓ |
| Lingkungan | `code.python`, `code.pandas`, `code.numpy` | 3.12.10, 3.1.2, 2.5.5 | sama | 3.12.10, 3.1.2, 2.5.5 | ✓ |
| Equity | `initial_equity` | 1000.0 | 1000.0 | 1000 | ✓ |
| Risiko | `risk_pct` | 1.0 | 1.0 | 1% | ✓ |
| Lot minimum, setup tak terjangkau dilewati | `min_lot`, `undersized_policy` | 0.01, `skip` | 0.01, `skip` | 0,01, dilewati | ✓ |
| Partial 50% di 1R | `partial_fraction`, `partial_at_r` | 0.5, 1.0 | 0.5, 1.0 | 50%, 1R | ✓ |
| Breakeven di 1R | `breakeven_at_r` | 1.0 | 1.0 | 1R | ✓ |
| Trail 2×ATR mulai 2R | `trail_atr_mult`, `trail_at_r` | 2.0, 2.0 | 2.0, 2.0 | 2×ATR, 2R | ✓ |
| Time stop | `time_stop_bars` | 12 | 12 | 12 bar | ✓ |
| Batas rugi harian dan mingguan | `daily_loss_limit_r`, `weekly_loss_limit_r` | 2.0, 4.0 | 2.0, 4.0 | 2R, 4R | ✓ |
| Risiko dipotong setengah saat DD 10% | `drawdown_derisk_pct`, `drawdown_derisk_factor` | 10.0, 0.5 | 10.0, 0.5 | 10%, setengah | ✓ |
| Sesi | `sessions` | asia, london, ny | asia, london, ny | Asia, London, NY | ✓ |
| RR minimum | `min_rr` | `null` | `null` | 1,5 | ✓, lihat catatan |
| Batas gap | `max_entry_gap_atr` | 0.3 | 0.3 | 0,3 × ATR(14) | ✓ |
| Jendela sebelum 2023-01-01 | `request.until`, `window.last_bar_utc` | `2023-01-01`, `2022-12-30 21:45:00+00:00` | sama | sebelum 2023-01-01 | ✓ |
| Spread | `spread` | 0.25 | 0.375 | 0,25 / 0,375 | ✓ |
| Komisi per lot | `commission_per_lot` | 7.0 | 10.5 | 7,0 / 10,5 | ✓ |
| Slippage | `slippage` | 0.0 | 0.1 | 0 / 0,10 | ✓ |
| Blackout berita tidak diterapkan | `assumptions.news_blackout` | TIDAK DITERAPKAN (B3) | sama | tidak diterapkan | ✓ |

**Catatan RR minimum.** `min_rr: null` bukan berarti tanpa batas RR. Di `e2d5946`, `xauusd/engine.py` baris 421
memakai `getattr(strategi, "min_rr", MIN_RR)` bila `Config.min_rr` kosong. trend dan smc punya `min_rr = 1.5`
bawaan konstruktor, sedangkan breakout memakai `MIN_RR = 1.5` dari `xauusd/strategies/base.py`. Ketiganya dibuat
tanpa argumen (`REGISTRY[name]()` di `xauusd/diagnostik.py`). Hitungan setup yang dilewati karena RR di §3
(smc 3 dan 6) konsisten dengan batas itu.

**Field `config` yang tidak dikunci lembar §3.** `lot_step` 0.01, `max_lot` 100.0, `timeframe_minutes` 15,
`leverage` `null`, `stop_out_pct` `null`, `financing_per_lot_night` 0.0, `rollover_hour_utc` 21 dan
`triple_weekday` 2. Nilainya sama di kedua skenario dan sama dengan default `Config` di `e2d5946`, jadi sesuai
kalimat lembar "parameter bawaan, tidak ada yang diubah".

**Yang tidak bisa dicocokkan dari kedua berkas ini.** SHA-256 manifest #208 (pembanding) tidak tercatat di
manifest ulangan. Pemeriksaannya sebelum run sudah dilaporkan di §4, dan tidak diulang di sini, karena izin tugas
ini hanya mencakup manifest ulangan dan log run.

## 6. Bukti run hanya sekali

Dari `C:\QuantLab\riset\run_ulangan_20261225.log` (48 baris):

| Hal | Isi log |
|---|---|
| Mulai | baris 1: `MULAI 2026-12-25T00:58:01.1458201Z` |
| Selesai | baris 42: `SELESAI 2026-12-25T00:58:25.3722232Z EXIT=0`, jadi durasinya ±24,2 detik |
| Pemanggilan `xauusd.diagnostik` selain `--verify` | **1**: satu pasangan `MULAI`/`SELESAI`, satu baris `Status: SELESAI_DIAGNOSTIK`, satu `Digest hasil` dan satu baris `Manifest:` |
| Pemanggilan `--verify` | 1: baris 45–47, `REPRODUKSI: COCOK`, `VERIFY_EXIT=0` |
| Pemeriksaan sesudah run | baris 43 `SMC IDENTIK`, baris 44 `xauusd_dirty` false, baris 48 SHA manifest `E41F050B…CC22` |

Batasnya: log ini hanya mencatat apa yang dijalankan lewat pembungkus run. Bahwa tidak ada run lain di luar log
itu didukung oleh pemeriksaan sebelum run di §4 (folder `hasil_ulangan` belum ada, tidak ada entri lain di log),
bukan oleh log ini sendiri.

## 7. Pembanding #208 (`biaya_stress`, deskriptif saja)

| Strategi | #208 (a7fea90) | Ulangan (e2d5946) |
|---|---|---|
| breakout | 1 trade, E −0,668R | 49 trade, PF 0,47, E −0,201R |
| trend | 33 trade, PF 0,82, E −0,025R | 152 trade, PF 0,50, E −0,282R |
| smc | 51 trade, PF 0,39, E −0,262R | identik |

Jumlah trade breakout dan trend naik karena perbaikan TP dari harga entry ([#209](https://github.com/2013tib-droid/Xauusd/pull/209)).
Batas gap ([#214](https://github.com/2013tib-droid/Xauusd/pull/214)) hanya bisa melewatkan setup, di run ini 2 setup trend per skenario (§3).
Expectancy trend memburuk pada sampel yang lebih besar.
Angka ini tidak dipakai untuk memilih strategi atau parameter.

## 8. Catatan

- Pesan `trading_plan_s8` di manifest masih menyebut "minimum mutlak 100" untuk sampel kecil. Penilaian di atas
  memakai minimum 200 dari keputusan owner 24 Des (lembar §1). Untuk run ini verdict-nya sama.
- Blackout berita §7 tidak diterapkan (B3), jadi hasil ini lebih optimis daripada rencana.
- Tidak ada yang disentuh di luar riset: deployment, MT5, task terjadwal, B22d, S15, V0a, L8 dan pilot tetap HOLD.
  Tidak ada reboot. Trading tetap NO-GO.

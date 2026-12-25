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

## 5. Pembanding #208 (`biaya_stress`, deskriptif saja)

| Strategi | #208 (a7fea90) | Ulangan (e2d5946) |
|---|---|---|
| breakout | 1 trade, E −0,668R | 49 trade, PF 0,47, E −0,201R |
| trend | 33 trade, PF 0,82, E −0,025R | 152 trade, PF 0,50, E −0,282R |
| smc | 51 trade, PF 0,39, E −0,262R | identik |

Jumlah trade breakout dan trend naik karena perbaikan TP dari harga entry ([#209](https://github.com/2013tib-droid/Xauusd/pull/209))
dan batas gap ([#214](https://github.com/2013tib-droid/Xauusd/pull/214)). Expectancy trend memburuk pada sampel yang lebih besar.
Angka ini tidak dipakai untuk memilih strategi atau parameter.

## 6. Catatan

- Pesan `trading_plan_s8` di manifest masih menyebut "minimum mutlak 100" untuk sampel kecil. Penilaian di atas
  memakai minimum 200 dari keputusan owner 24 Des (lembar §1). Untuk run ini verdict-nya sama.
- Blackout berita §7 tidak diterapkan (B3), jadi hasil ini lebih optimis daripada rencana.
- Tidak ada yang disentuh di luar riset: deployment, MT5, task terjadwal, B22d, S15, V0a, L8 dan pilot tetap HOLD.
  Tidak ada reboot. Trading tetap NO-GO.

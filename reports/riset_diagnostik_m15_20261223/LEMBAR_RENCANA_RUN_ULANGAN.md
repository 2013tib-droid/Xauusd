# Lembar rencana: ulangan backtest diagnostik GOLD M15 2020–2022

Tanggal: 24 Des 2026 · Status: **diizinkan owner 25 Des 2026 untuk satu run** · Data asli yang dibuka untuk menyiapkan lembar ini: tidak ada

Ulangan ini adalah **percobaan kedua** di data yang sama dengan [#208](LAPORAN_IQA_DIAGNOSTIK_M15_2020_2022.md).
Dasarnya [putusan IQA #209](https://github.com/2013tib-droid/Xauusd/pull/209#issuecomment-8022134634), jawaban 2 dan 4 serta syarat 2.

## 1. Keputusan owner (24 Des 2026, sebelum run baru)

Owner menyampaikan tiga keputusan ini di sesi kerja 24 Des, sebelum ada run baru. Lembar ini adalah catatan
tertulisnya di repo.

| Hal | Keputusan |
|---|---|
| Batas gap | Setup breakout dan trend dilewati bila \|open bar entry − close bar sinyal\| **> 0,3 × ATR(14)** bar sinyal, dua arah. Tepat di batas masih diambil. smc tidak dikenai. Ini asumsi eksekusi backtester; `docs/TRADING_PLAN.md` tidak diubah. |
| T2 dari #208 | Minimum **200 trade** tetap. Tidak ada alternatif 12 bulan data. |
| T3 dari #208 | Expectancy harus **> 0,15R**. Tepat 0,15R gagal. |

Angka 0,3 tidak boleh disetel sesudah hasil terlihat. Teks TRADING_PLAN §8 masih berbunyi "200 trade atau
12 bulan data M15"; penyelarasannya dibahas di review bulanan, bukan di sini.

## 2. Syarat sebelum run

| # | Syarat | Status 24 Des |
|---|---|---|
| 1 | Batas gap, penghitung setup yang dilewati, dan T3 sudah direview IQA dan di-merge | [review independen PASS](https://github.com/2013tib-droid/Xauusd/pull/214#issuecomment-8037620471); terpenuhi saat #214 di-merge |
| 2 | SHA run diisi di §3 dan lolos pemeriksaan kode | terpenuhi 25 Des: `e2d5946`, diff `xauusd/` kosong |
| 3 | Izin tertulis owner untuk **satu** run ini, menyebut SHA run dan SHA-256 data | terpenuhi 25 Des: [izin owner di #214](https://github.com/2013tib-droid/Xauusd/pull/214#issuecomment-8051479787) |

Persetujuan atas PR yang memuat lembar ini bukan izin run.

## 3. Yang dikunci

| Item | Nilai |
|---|---|
| Kode kandidat | `7480bf9b4d5a21c66eff473636a7322c50fdfbb7` |
| SHA run (commit `main` sesudah merge) | `e2d5946a3e993f9e1876d73a78a31434badd93a1` (merge #214), diisi 25 Des 2026 sebelum run. `git diff --stat 7480bf9 e2d5946 -- xauusd/` kosong |
| Data | `C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv`, 4.421.828 byte, 70905 bar |
| SHA-256 data | `fbfe01db9928cd26e9f5b1d7f8ec78f918941dd96a677ca62a7812a2bccbf9f8` |
| Zona | `Europe/Athens` |
| Lingkungan, sama dengan #208 | Python 3.12.10, pandas 3.1.2, numpy 2.5.5 |
| Manifest #208 sebagai pembanding | `C:\QuantLab\riset\hasil\manifest.json`, SHA-256 `775e086d324fd90abdfef496e328f688542f17a51a255deade5cbcaac54c92b3` |

**Pemeriksaan kode.** `git diff --stat <kode kandidat> <SHA run> -- xauusd/` harus kosong. Bila ada isinya
(misalnya PR briefing menyentuh `xauusd/engine.py`), IQA harus menyatakan tertulis bahwa SHA run itu setara
sebelum run dimulai.

**Parameter bawaan, tidak ada yang diubah.** Equity 1000, risiko 1%, lot minimum 0,01 (setup yang tidak
terjangkau dilewati), partial 50% di 1R, breakeven di 1R, trail 2×ATR mulai 2R, time stop 12 bar, batas rugi
2R harian dan 4R mingguan, risiko dipotong setengah saat drawdown 10%, sesi Asia, London dan NY, RR minimum
1,5, batas gap 0,3 × ATR(14). Jendela berakhir sebelum 2023-01-01.

| Skenario | Spread | Komisi / lot | Slippage |
|---|---|---|---|
| `base` (dilaporkan saja) | 0,25 | 7,0 | 0 |
| **`biaya_stress` (dasar penilaian)** | 0,375 | 10,5 | 0,10 |

Blackout berita §7 tidak diterapkan karena kalender historis belum qualified (B3), sama seperti #208. Hasilnya
jadi lebih optimis daripada rencana.

## 4. Perintah

Dari worktree bersih di SHA run, di PowerShell. Folder keluaran harus baru, karena alat ini menimpa manifest
yang sudah ada.

```powershell
git rev-parse HEAD                       # = SHA run di §3
git status --porcelain                   # kosong
(Get-FileHash C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv -Algorithm SHA256).Hash   # = SHA-256 data di §3
(Get-FileHash C:\QuantLab\riset\hasil\manifest.json -Algorithm SHA256).Hash            # = manifest #208 di §3
Test-Path C:\QuantLab\riset\hasil_ulangan                                              # False

# Satu kali.
python -m xauusd.diagnostik --data C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv --source-tz Europe/Athens --out C:\QuantLab\riset\hasil_ulangan

# Pemeriksaan smc terhadap #208, sebelum membaca verdict breakout dan trend.
@'
import json
lama, baru = (json.load(open(p, encoding="utf-8")) for p in (
    r"C:\QuantLab\riset\hasil\manifest.json", r"C:\QuantLab\riset\hasil_ulangan\manifest.json"))
kunci = ("summary", "per_tahun", "skipped_undersized_min_lot", "partial_blocked_at_min_lot")
beda = [(s, k) for s in ("base", "biaya_stress") for k in kunci
        if lama["results"][s]["strategi"]["smc"][k] != baru["results"][s]["strategi"]["smc"][k]]
print("SMC IDENTIK" if not beda else f"BERHENTI, SMC BERBEDA: {beda}")
'@ | python -

# Reproduksi, bukan run kedua: parameter dibaca dari manifest dan tidak ada berkas yang ditulis.
python -m xauusd.diagnostik --verify C:\QuantLab\riset\hasil_ulangan\manifest.json --data C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv
```

`--verify` terhadap manifest #208 tidak dipakai di sini. Keluaran sekarang memuat kolom baru, jadi digest-nya
pasti berbeda. Manifest itu hanya bisa direproduksi di `a7fea90`.

## 5. Penilaian

Dinilai per strategi dari **`biaya_stress`** saja. Keempatnya harus terpenuhi:

| Kriteria | Lolos bila |
|---|---|
| Profit factor | ≥ 1,3 |
| Drawdown maksimum | ≤ 15% |
| Expectancy | > 0,15R |
| Jumlah trade | ≥ 200 |

- **Satu run, hasilnya final.** Tidak ada penyetelan parameter dan tidak ada run tambahan sesudah hasil terlihat.
- **Bila lolos**, statusnya kandidat untuk ditinjau IQA. Itu tidak membuka demo, karena data ini sudah pernah dipakai.
- **Bila tidak lolos**, itu dicatat apa adanya sebagai percobaan kedua.
- **Laporan wajib memuat** jumlah setup yang dilewati karena gap, RR dan lot minimum, untuk ketiga strategi dan
  kedua skenario. Setiap setup dihitung sekali, menurut penyebab pertama yang kena (urutannya gap, RR, lot
  minimum). Setup yang SL-nya sudah terlewati di open masuk hitungan RR.

## 6. Kapan berhenti

Berhenti dan lapor ke owner dan IQA, tanpa mengulang run, bila salah satu terjadi:

**Sebelum run**
1. SHA run, SHA-256 data atau SHA-256 manifest #208 tidak cocok dengan §3, atau worktree tidak bersih.
2. `xauusd/` di SHA run berbeda dari kode kandidat tanpa pernyataan setara dari IQA.
3. Izin tertulis owner belum ada.
4. Folder keluaran sudah ada.
5. Versi Python, pandas atau numpy berbeda dari §3.

**Saat atau sesudah run**

6. `cekdata` memberi JANGAN LANJUT, atau perintah selesai dengan exit code selain 0. Run yang gagal di tengah
   jalan tetap tidak diulang tanpa keputusan owner.
7. Manifest mencatat `xauusd_dirty` selain `false`, atau bar terakhir di jendela mencapai 2023.
8. **smc tidak identik dengan #208.** Hasil breakout dan trend tidak dipakai sampai penyebabnya diketahui.
   Acuan `biaya_stress`: 51 trade, PF 0,39, E −0,262R, lot minimum 47. Acuan `base`: 59 trade, PF 0,52,
   E −0,193R, lot minimum 41.
9. `--verify` memberi TIDAK COCOK.

## 7. Di luar lembar ini

Data 2023 ke atas, order, MT5, scheduled task, dan perubahan apa pun di deployment VPS. CSV, manifest dan
ringkasan tetap di penyimpanan privat VPS dan tidak di-commit. B22d, S15, V0a, L8 dan pilot tetap HOLD, dan
trading tetap NO-GO.

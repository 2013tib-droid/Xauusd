# Laporan IQA — Backtest diagnostik GOLD M15 2020–2022 (data VPS)

Tanggal: 23 Des 2026 · Status: **SELESAI_DIAGNOSTIK, semua strategi TIDAK LOLOS §8** · Meminta: disposisi IQA (§10), **masih terbuka**

> DIAGNOSTIK: data belum qualified, bukan Phase 04, bukan bukti edge. Angka di laporan ini tidak boleh
> dipakai untuk memilih strategi atau mengubah parameter.

> **Keterbatasan yang ditemukan sesudah run (23 Des, T4).** Hasil breakout dan trend **belum menguji kedua
> strategi itu secara utuh**, karena bug backtester di `a7fea90` membuang sebagian setup sebelum menjadi trade.
> Verdict tetap **TIDAK LOLOS** untuk ketiga strategi, dan angka di laporan ini tidak diubah. Rincian di §9 T4.

> **Status merge.** Laporan ini di-merge atas keputusan owner untuk menyimpan catatan. Disposisi IQA (§10) masih
> terbuka, dan merge ini **bukan penerimaan IQA**.

## 1. Ringkasan

- **Data:** histori GOLD M15 diunduh dari MT5 demo di VPS, hanya baca. Hasilnya 70905 bar, 2020-01-02 sampai 2022-12-30 jam server. Jumlah bar dan rentangnya sama dengan acuan file lama.
- **Cek data:** `cekdata` memberi verdict BOLEH LANJUT dan memilih zona Europe/Athens sebagai yang paling cocok. Owner menetapkan zona itu secara tertulis.
- **Skenario penilaian:** owner menetapkan `biaya_stress` sebagai dasar penilaian §8 **sebelum hasil dilihat**, karena median spread data (0,33) lebih besar dari spread base (0,25).
- **Run:** `xauusd.diagnostik` dijalankan **sekali** dengan parameter bawaan. Ketiga strategi (breakout, trend, smc) gagal §8 di `biaya_stress` maupun `base`. Kriteria yang gagal: profit factor, expectancy dan jumlah trade. Drawdown lolos di semua strategi.
- **Reproduksi:** `--verify` memberi COCOK. SHA data, digest hasil dan commit kode sama.

## 2. Otorisasi dan batas

| Item | Isi |
|---|---|
| Izin owner | (a) unduh GOLD M15 2020–2022 lewat MT5 demo, hanya baca; (b) satu backtest diagnostik. B22d ditunda atas keputusan owner. |
| Keputusan owner sesudah cek data | Zona Europe/Athens untuk file SHA `fbfe01db…bf9f8`. Pergeseran 1 jam minggu 2020-W23 diterima untuk diagnostik ini saja. Data tidak diubah, termasuk 7 lonjakan harga. Penilaian §8 memakai `biaya_stress`, ditetapkan sebelum hasil dilihat. |
| Batas yang dipatuhi | Tidak ada data 2023 ke atas. Tidak ada order, scheduled task, reboot, resync, push atau upload data. Nomor akun tidak ditampilkan. Deployment, venv, config dan worktree lain tidak disentuh. S15, V0a, L8 dan pilot tetap HOLD. |
| Algo trading MT5 | `[Experts] Enabled=0` sebelum dan sesudah, dibaca dari `C:\QuantLab\mt5\Config\common.ini`. |

## 3. Provenance

| Artefak | Lokasi | SHA-256 | Waktu (UTC) |
|---|---|---|---|
| Data export | `C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv` (4.421.828 byte) | `fbfe01db9928cd26e9f5b1d7f8ec78f918941dd96a677ca62a7812a2bccbf9f8` | 2026-12-23T13:51:42Z |
| Skrip unduh (teks dari owner, tanpa perubahan) | `C:\QuantLab\riset\unduh_m15.py` | `39c650cc301f9ef21b987952b811fb6c706ba45400cee8478952072f1fb3e29f` | 13:51:11Z |
| Config start MT5 (`[Charts] MaxBars=1000000` saja) | `C:\QuantLab\riset\mt5-maxbars.ini` | `913e177f020c608cb6a1d434ae02f09c561d0a6c2ba3994c7b5202134b062bee` | 13:50:39Z |
| Manifest diagnostik | `C:\QuantLab\riset\hasil\manifest.json` | `775e086d324fd90abdfef496e328f688542f17a51a255deade5cbcaac54c92b3` | 14:00:09Z |
| Ringkasan diagnostik | `C:\QuantLab\riset\hasil\ringkasan.txt` | `f6c750678fbbf85da13adb4a6299f71fb8bae438bf085bc575f4ffd11c6b009a` | 14:00:09Z |
| Digest hasil (`results_sha256`) | di dalam manifest | `dd38d75f785cd33a2abd4d59eaef03922e603897beae2db6c6a8cc8b9bd3edab` | — |

Semua artefak di tabel ini ada di penyimpanan privat VPS dan tidak di-commit ke repo (lihat §11).

**Lingkungan:**
- **Kode:** worktree `C:\QuantLab\riset\wt`, detached pada `a7fea9020f2fbc3006cd9aa672c1330276ea4216` (merge #206). Manifest mencatat `xauusd_dirty: false`, dan `git status` bersih sebelum dan sesudah semua run.
- **Venv:** `C:\QuantLab\riset\venv`, Python 3.12.10, pandas 3.1.2, numpy 2.5.5, MetaTrader5 5.0.6231. Dependensi tarikan: python-dateutil 4.0.0, tzdata 2026.6.
- **MT5:** `C:\QuantLab\mt5\terminal64.exe` 5.0.0.6415, mode portable. Akun demo (`trade_mode = 0`); nomor akun tidak dicatat.

## 4. Urutan langkah

| Waktu (UTC) | Langkah | Hasil |
|---|---|---|
| ±13:48 | Cek sesi paralel; buat worktree dan venv | Tidak ada sesi lain di tahap ini. Versi paket sesuai pin. |
| 13:50:41 | MT5 belum berjalan, jadi dimulai: `/portable /config:mt5-maxbars.ini` (PID 208) | Berjalan |
| 13:51 | `unduh_m15.py` | exit 0: `bar 70905 \| awal 2020-01-02 09:00 \| akhir 2022-12-30 23:45 \| jam server` |
| sesudah 13:51:42 | MT5 ditutup (CloseMainWindow; hanya karena sesi ini yang memulainya) | Tidak ada terminal64 tersisa. `MaxBars` di common.ini tetap 100000 (tidak permanen). `Experts Enabled=0`. |
| ±13:52 | `python -m xauusd.cekdata --data <file>`, lalu dengan `--source-tz Europe/Athens` | Keduanya exit 0, BOLEH LANJUT |
| — | **BERHENTI**, menunggu keputusan zona dari owner | Keputusan tertulis diterima (§2) |
| 14:00:09 | `python -m xauusd.diagnostik --data <file> --source-tz Europe/Athens --out C:\QuantLab\riset\hasil` (satu kali) | exit 0, SELESAI_DIAGNOSTIK |
| 14:00–14:09 | `--verify hasil\manifest.json` atas permintaan owner | REPRODUKSI: COCOK. SHA manifest sama sebelum dan sesudah. |

## 5. Cek data (`cekdata`)

**Perbandingan zona (run tanpa `--source-tz`):**

| Zona | Pergeseran celah (panas / dingin) | Minggu meleset | Jam puncak |
|---|---|---|---|
| **Europe/Athens** | +0 / +0 j | **1** | 09:00 NY, sesuai |
| NY+7 | +0 / +0 j | 11 | 09:00 NY, sesuai |
| Etc/GMT-2 | +1 / +0 j | 65 | 10:00 NY |
| UTC | +3 / +2 j | 65 | 12:00 NY, TIDAK sesuai |
| Etc/GMT-3 | +0 / −1 j | 66 | 09:00 NY |

Run dengan `--source-tz Europe/Athens` memberi temuan yang sama, dan tidak ada kandidat lain yang lebih cocok.

| Pemeriksaan | Level | Isi |
|---|---|---|
| Struktur / timeframe | OK | 70905 baris, semua terbaca; M15 |
| Rentang | CATATAN | 35,9 bulan; berhenti di 2022-12-30, sesuai batas tanpa data 2023 ke atas |
| Zona waktu | CATATAN | 1 minggu bergeser 1 jam: **2020-W23**. Lihat temuan T1. |
| Celah | OK | 150 akhir pekan, 601 jeda harian, 24 penutupan panjang (libur), 0 lubang kecil |
| OHLC | OK | low ≤ open/close ≤ high, harga > 0 |
| Lonjakan | CATATAN | 7 bar; terbesar 2021-08-09 01:45, range 73,12 (≈53× median). Belum dicocokkan dengan chart. Data tidak diubah, atas keputusan owner. |
| Spread | INFO | median 33 point (≈$0,33), p95 38 point (≈$0,38), dengan asumsi 1 point = 0,01; field `point` di spec belum dikonfirmasi |

**Saat dimuat oleh diagnostik:** `rows_read=70905`, `rows_kept=70905`, dengan nol baris dibuang di semua alasan, termasuk jam DST yang ambigu. Jendela UTC: 2020-01-02 07:00 sampai 2022-12-30 21:45. Bar per tahun: 2020 23645, 2021 23607, 2022 23653.

## 6. Hasil

**Konfigurasi bawaan:**
- **Modal dan ukuran posisi:** equity 1000, risk 1%, lot minimum 0,01, `undersized_policy = skip`.
- **Manajemen posisi:** partial 50% di 1R, breakeven di 1R, trail di 2R (2× ATR), time stop 12 bar.
- **Batas kerugian:** 2R harian, 4R mingguan; risiko dipotong setengah saat drawdown 10%.
- **Sesi:** Asia, London, NY.
- **Biaya:** spread konstan. Spread historis per bar tidak dipakai.
- **Blackout berita (TRADING_PLAN §7):** tidak diterapkan karena kalender historis belum qualified (B3). Hasil jadi lebih optimis daripada rencana.

| Skenario | Spread | Komisi / lot | Slippage |
|---|---|---|---|
| base | 0,25 | 7,0 | 0 |
| biaya_stress | 0,375 | 10,5 | 0,10 |

### 6.1 `biaya_stress` (dasar penilaian §8)

| Strategi | Trade | PF | Max DD | Expectancy | Win rate | Net USD | Skip lot min | Partial terblokir lot min |
|---|---|---|---|---|---|---|---|---|
| breakout | 1 | 0,00 | 0,38% | −0,668R | 0,0% | −3,79 | 0 | 0 |
| trend | 33 | 0,82 | 6,04% | −0,025R | 42,4% | −21,55 | 1 | 6 |
| smc | 51 | 0,39 | 10,97% | −0,262R | 37,3% | −96,64 | 47 | 6 |

| Strategi | 2020 | 2021 | 2022 |
|---|---|---|---|
| breakout | 1 trade, WR 0%, E −0,668R | — | — |
| trend | 7 trade, WR 28,6%, E −0,396R | 10 trade, WR 30,0%, E −0,098R | 16 trade, WR 56,2%, E +0,184R |
| smc | 19 trade, WR 31,6%, E −0,329R | 24 trade, WR 37,5%, E −0,271R | 8 trade, WR 50,0%, E −0,076R |

### 6.2 `base` (dilaporkan, bukan dasar penilaian)

| Strategi | Trade | PF | Max DD | Expectancy | Win rate | Net USD | Skip lot min | Partial terblokir lot min |
|---|---|---|---|---|---|---|---|---|
| breakout | 9 | 1,20 | 2,01% | +0,012R | 22,2% | +3,75 | 4 | 2 |
| trend | 88 | 0,79 | 7,49% | −0,058R | 36,4% | −61,74 | 7 | 17 |
| smc | 59 | 0,52 | 10,19% | −0,193R | 33,9% | −82,76 | 41 | 7 |

| Strategi | 2020 | 2021 | 2022 |
|---|---|---|---|
| breakout | 6 trade, WR 0%, E −0,471R | 2 trade, WR 50%, E +0,731R | 1 trade, WR 100%, E +1,469R |
| trend | 22 trade, WR 31,8%, E −0,111R | 26 trade, WR 26,9%, E −0,200R | 40 trade, WR 45,0%, E +0,062R |
| smc | 19 trade, WR 31,6%, E −0,300R | 26 trade, WR 34,6%, E −0,189R | 14 trade, WR 35,7%, E −0,056R |

Hasil per tahun berasal dari satu run kontinu. Ini deskripsi stabilitas, bukan walk-forward.

## 7. Penilaian terhadap TRADING_PLAN §8 langkah 1

Teks rujukan (`docs/TRADING_PLAN.md` baris 279–281): *"minimal 200 trade atau 12 bulan data M15. Kriteria lolos: Profit Factor ≥ 1,3, max drawdown ≤ 15%, expectancy > 0,15R."*

| Kriteria | breakout | trend | smc |
|---|---|---|---|
| PF ≥ 1,3 | gagal (0,00) | gagal (0,82) | gagal (0,39) |
| Max DD ≤ 15% | lolos | lolos | lolos |
| Expectancy > 0,15R | gagal | gagal | gagal |
| ≥ 200 trade, atau 12 bulan data | Data 35,9 bulan (≥ 12 bulan). Trade 1, jauh di bawah 200 | Trade 33 | Trade 51 |
| **Verdict (`biaya_stress`)** | **TIDAK LOLOS** | **TIDAK LOLOS** | **TIDAK LOLOS** |

Di `base` verdict-nya sama untuk ketiga strategi. Angka terbaik di base: PF 1,20 dan E +0,012R (breakout, 9 trade). Kesimpulan tidak bergantung pada tafsiran syarat jumlah trade (temuan T2), karena PF dan expectancy gagal di semua kasus.

## 8. Reproduksi

```
python -m xauusd.diagnostik --verify C:\QuantLab\riset\hasil\manifest.json --data C:\QuantLab\riset\XAUUSD_M15_2020_2022_vps.csv
REPRODUKSI: COCOK   (exit 0; tidak ada baris selisih)
```

- **Yang dibandingkan:** SHA data, `results_sha256` dan commit kode; ketiganya sama.
- **Cara kerja:** mode verify menjalankan ulang dengan parameter yang tercatat di manifest (`request`, `now = 2026-12-23`) dan tidak menulis berkas apa pun.
- **Bukan run tambahan:** verify tidak termasuk "run kedua" untuk memperbaiki hasil. Parameternya identik.

## 9. Temuan untuk IQA

| ID | Temuan | Dampak pada kesimpulan |
|---|---|---|
| T1 | Pergeseran 1 jam di 2020-W23 (awal Juni). Penjelasan bawaan `cekdata` (jeda DST AS/Eropa di Maret dan Okt–Nov) **tidak cocok** untuk Juni. Penyebabnya belum diketahui: bisa perilaku server broker saat itu, bisa data. Diterima owner untuk diagnostik ini saja. | Kecil: 1 dari sekitar 150 minggu |
| T2 | **Kode dan teks §8 berbeda dalam syarat jumlah trade.** `xauusd/metrics.py:102-123` (`passes()`) menggagalkan semua strategi dengan < 200 trade (< 100: "minimum mutlak"; 100–199: "sampel terbatas"). Alternatif "atau 12 bulan data" tidak diterapkan. Laporan owner sebelumnya menyebut batas kode "100 trade"; yang benar, efektifnya 200. | Tidak ada: PF dan expectancy tetap gagal |
| T3 | Expectancy diperiksa dengan `< 0,15` (`metrics.py:121`), sehingga tepat 0,15R akan lolos. Teks §8 berbunyi "> 0,15R" (ketat). | Tidak ada di run ini; kasus batas |
| T4 | Jumlah trade di `biaya_stress` jauh lebih kecil daripada di `base`: breakout 9 → 1, trend 88 → 33, smc 59 → 51. **Penyebabnya sudah ditemukan** sesudah run: bug backtester, lihat [rincian T4](#rincian-t4) di bawah tabel, [#209](https://github.com/2013tib-droid/Xauusd/pull/209) dan [komentar 23 Des](https://github.com/2013tib-droid/Xauusd/pull/208#issuecomment-7996343822). | Verdict tidak berubah. Hasil breakout dan trend belum menguji strategi secara utuh, dan sampel stress makin kecil |
| T5 | Banyak setup terlewat karena lot minimum di equity 1000 dan risk 1%: smc 41 (base) dan 47 (stress). Ada juga partial close yang terblokir lot minimum. | Hasil smc dipengaruhi ukuran akun |
| T6 | Spread data (median ≈ 0,33) di atas spread base (0,25); stress = 0,375. Spread konstan, bukan per bar; blackout berita tidak diterapkan. | Base cenderung optimis. Ini dasar penetapan `biaya_stress`. |
| T7 | Output konsol `cekdata` tidak disimpan sebagai berkas terpisah. Temuannya tercatat lengkap di `manifest.json` → `cekdata.temuan`, dan ringkasannya ada di §5. | Tidak ada |
| T8 | Sumber data adalah server demo broker. Satuan `point` untuk spread belum dikonfirmasi dari spec simbol. | Data belum qualified (label DIAGNOSTIK) |

### Rincian T4

Ditambahkan 23–24 Des 2026, sesudah run. Sumber: [#209](https://github.com/2013tib-droid/Xauusd/pull/209) (draft, belum di-merge) dan [komentar 23 Des di #208](https://github.com/2013tib-droid/Xauusd/pull/208#issuecomment-7996343822).

- **Bug 1, penyebab utama.** Breakout dan trend menghitung TP (1,5 × jarak SL) dari harga *close* bar sinyal. Engine lalu memeriksa RR ≥ 1,5 dari harga *entry*, sesudah spread dan slippage. RR-nya sering turun sedikit di bawah 1,5, sehingga setup ditolak tanpa tercatat di laporan. Makin besar biaya, makin banyak yang ditolak.
- **Bug 2.** `enforce_rr` membuang RR tepat 1,5 yang terbaca `1,4999999999999998` karena pembulatan float.

Bagian setup yang ditolak karena RR di kode `a7fea90`, menurut #209. **Ini data sintetis** (3 seed, 70.000 bar per seed), bukan data laporan ini:

| Strategi | `base` | `biaya_stress` |
|---|---|---|
| breakout | 46–57% | 100% |
| trend | 44–50% | 94–95% |
| smc | 2–4% | 7–10% |

**Porsinya di data asli belum dihitung.** Pola di laporan ini searah dengan tabel itu, tetapi bukan pengukurannya.

Artinya untuk laporan ini:
- **Verdict tetap TIDAK LOLOS** untuk ketiga strategi. Tidak ada yang boleh maju ke forward test demo.
- **breakout dan trend:** angkanya hanya berasal dari setup yang tersisa sesudah bug, jadi belum menguji kedua strategi itu secara utuh. Ini bukan tanda bahwa keduanya menguntungkan.
- **smc:** memakai TP level tetap dan hampir tidak terdampak di data sintetis. Hasil buruknya tidak dijelaskan oleh bug ini.
- Angka di §6–§8 tidak diubah dan tidak ada run baru. Hasil itu tetap keluaran kode `a7fea90`. Kode dengan perbaikan #209 bisa memberi angka berbeda, jadi `--verify` terhadap manifest ini perlu dijalankan di `a7fea90`.

## 10. Permintaan disposisi IQA

**Status: masih terbuka.** Laporan ini di-merge atas keputusan owner untuk menyimpan catatan. Merge itu bukan penerimaan IQA dan tidak menjawab satu pun butir di bawah.

1. Terima atau tolak hasil ini sebagai **catatan diagnostik percobaan pertama**: ketiga strategi tidak lolos §8 langkah 1 di `biaya_stress`, dengan data dan kode di §3, dan dengan keterbatasan T4 untuk breakout dan trend.
2. T2 dan T3: apakah `passes()` perlu diselaraskan dengan teks §8 (syarat "atau 12 bulan" dan ">" ketat), atau teks §8 yang perlu diperjelas? Perubahan apa pun dilakukan lewat PR terpisah, tidak menyentuh hasil ini.
3. T1: apakah perlu investigasi terpisah atas penyebab 2020-W23? Investigasi itu tanpa run backtest baru untuk memperbaiki hasil.
4. T4: penyebabnya sudah ditemukan, jadi yang diminta sekarang adalah review perbaikannya di [#209](https://github.com/2013tib-droid/Xauusd/pull/209). Bila diterima, tentukan syarat ulangan. Usulan di #209: satu kali, data dan parameter sama, dinilai dari `biaya_stress`, dan dicatat sebagai percobaan kedua di data yang sama. Ulangan tetap butuh izin tertulis owner.
5. Konfirmasi bahwa menurut §8 tidak ada strategi yang boleh maju ke forward test demo berdasarkan hasil ini.

## 11. Yang tidak dilakukan

- Tidak ada parameter yang diubah. Tidak ada run ulang selain `--verify` atas permintaan owner, dan tidak ada pencarian parameter.
- Tidak ada data 2023 ke atas yang diunduh atau dibuka. Jendela dipotong di `until = 2023-01-01`.
- Data, termasuk 7 lonjakan dan minggu 2020-W23, tidak ditambal.
- Tidak ada order, scheduled task, reboot, resync, push, upload, atau perubahan pengaturan Experts MT5.
- Hanya laporan ini yang dikirim ke GitHub, atas perintah owner. Data CSV, `manifest.json` dan
  `ringkasan.txt` tetap di penyimpanan privat VPS (`C:\QuantLab\riset`), sesuai `.gitignore`: data pasar
  dan manifest diagnostik tidak di-commit. Kecocokannya bisa diperiksa lewat SHA-256 di §3.

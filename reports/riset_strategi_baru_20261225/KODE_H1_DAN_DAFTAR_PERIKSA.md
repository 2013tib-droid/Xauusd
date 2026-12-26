# Kode H1 dan daftar periksa sesudah run

25 Des 2026, diperbarui 26 Des · Status penguncian dicatat di [#222](https://github.com/2013tib-droid/Xauusd/pull/222) · [Review independen](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078072990) atas `5b5798a` dan [review kalender, S1 dan S2](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078554235) atas `354214e`: keduanya PASS WITH CONDITIONS, semua syarat terpenuhi · Diuji dengan harga sintetis dan kalender asli

Ini langkah 3 di [§6 rencana](RENCANA_RISET_STRATEGI_BARU.md#6-urutan-izin). Aturannya tetap yang dikunci owner pada `5395e35`. Dokumen ini hanya menjelaskan kode yang menjalankannya. Bila ada yang berbeda, rencana yang benar dan kodenya yang harus diperbaiki.

**Yang masih menahan run:**

1. Review atas gabungan dengan [#228](https://github.com/2013tib-droid/Xauusd/pull/228) (`cekdata` menerima jeda 17.15 New York sebelum 21 Sep 2015) dan CI hijau, lalu owner mengunci SHA kodenya. Pelaksana run memanggil `cekdata`, dan versi sebelum #228 menolak data berjadwal lama walaupun zonanya benar.
2. Izin unduh harga (U1), lalu izin run yang menyebut SHA kode dan data.

## 1. Isi kode

| Berkas | Isi |
|---|---|
| `xauusd/riset_h1/strategi.py` | Sinyal H1 dan H1-T6 |
| `xauusd/riset_h1/kalender.py` | Membaca dan memeriksa kalender, menghitung hari yang dilewati |
| `xauusd/riset_h1/tahap.py` | Batas tanggal tiap tahap, urutan run, dan pemilihan H1 atau H1-T6 |
| `xauusd/riset_h1/jalankan.py` | Satu run, manifest, dan `--verify` |
| `xauusd/engine.py`, `web/js/engine.js` | Dua kolom sinyal opsional: `entry_at` (bar entry harus tepat jamnya) dan `exit_at` (ditutup menurut jam) |

Strategi yang tidak mengisi kedua kolom itu berjalan persis seperti sebelumnya. Ke-18 kasus paritas lama tidak berubah.

**H1 sengaja tidak masuk daftar strategi biasa.** Jadi H1 tidak muncul di briefing, `xauusd.run`, `xauusd.diagnostik` atau situs. Aturan sinyalnya juga tidak di-port ke JavaScript. Yang di-port dan diuji paritasnya hanya aturan jam di engine.

## 2. Tafsir yang perlu diperiksa

| # | Hal | Yang dipakai kode | Alasan |
|---|---|---|---|
| **P1** | **TP bila ada slippage** | 1,5 × (jarak SL + slippage) dari entry, yaitu rumus `plan_entry` yang sudah ada | Rencana menulis "1,5 × jarak SL". Tanpa slippage hasilnya sama. Di `biaya_stress`, TP jadi $0,15 lebih jauh. Kalau slippage tidak ikut, RR sesudah slippage turun di bawah 1,5 dan `plan_entry` menolak semua setup. **[Disetujui owner 25 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330)**, sebelum ada data yang dibuka. Teks rencana tidak diubah. |
| P2 | Arah bias | Bias H4 dan H1 harus sama dan tidak netral, tetapi tidak harus searah dengan trade | Itu bunyi §2.1. Perkiraan ±130 trade per tahun di §2.6 juga hanya cocok dengan bacaan ini. |
| P3 | Breakeven | Entry ditambah komisi dan slippage, dan hanya dipasang bila close sudah melewatinya | Perilaku engine yang sama dengan #217 |
| P4 | Tepat di ambang | Selisih sampai 0,000000001 dianggap tepat di ambang | Menutup pembulatan komputer, sama dengan batas gap |
| P5 | `tutup_terlambat` | Ditandai pada setiap posisi yang baru selesai sesudah jam tutupnya lewat, termasuk bila di bar itu harganya sudah melewati SL atau TP | Urutan exit §2.1 tetap berlaku di bar tersebut |
| P6 | 20 Maret 2015 | Hari itu masuk kelompok "sejak" | Hanya keterangan, tidak menentukan lolos |
| P7 | Acara Ketua Fed yang mendadak dan jam mulainya tidak tercatat | Hari itu dilewati. Acara mendadak yang jamnya tercatat tetap tidak dilewati. | Dua kalimat §2.1 berlaku bersamaan. **[Diputuskan owner 25 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330)**, sebelum ada data yang dibuka. |
| P8 | Berkas yang tidak menutup seluruh tahap | Ditolak bila bar pertama atau terakhirnya berjarak 4 hari atau lebih dari ujung tahap | Rencana tidak menyebut kasus ini. Tanpa penolakan, data yang mulai di tengah tahap memberi trade sebelum EMA dan ATR matang (R2 di [review #223](https://github.com/2013tib-droid/Xauusd/pull/223#issuecomment-8069540374)). Empat hari cukup untuk libur tahun baru yang menempel ke akhir pekan. Celah di tengah berkas tetap dibaca dari `cekdata`. **[Disetujui owner 25 Des 2026](https://github.com/2013tib-droid/Xauusd/pull/222#issuecomment-8078076330).** |

## 3. Yang ditolak kode

- SHA kode atau data berbeda dari yang disebut di izin, atau `xauusd/` punya perubahan lokal.
- Satu bar pun di luar tahap. Berkas tidak dipotong diam-diam, dan 2020–2022 ditolak di semua tahap.
- Berkas yang tidak menutup tahap dari awal sampai akhir (P8).
- Kalender tidak ada, tidak menutup seluruh tahap, atau salah satu jenis event kosong dalam satu tahun.
- Urutan §4.2 dilanggar: H1-T6 tanpa H1 yang lolos, validasi tanpa kedua hasil penemuan, calon yang tidak terpilih, atau holdout tanpa validasi yang lolos.
- Run kedua untuk strategi dan tahap yang sama. Run yang berhenti sebelum ada angka boleh diulang satu kali dengan SHA yang sama. Folder hasilnya tetap di repo dan tidak bisa dipilih lewat perintah. Untuk ulangan yang diizinkan §4.2, folder lama diganti namanya dan disimpan, tidak dihapus, lalu dicatat di §4.3.
- H1 dan H1-T6 di penemuan memakai SHA kode atau data yang berbeda. Jadi H1-T6 dijalankan dari commit yang sama dengan H1, walaupun sesudahnya ada commit catatan.
- `cekdata` memberi JANGAN LANJUT.

**Batas penjaga ini:** kode tidak bisa membuktikan bahwa izin owner sah, dan catatan di folder hasil bisa hilang, juga tidak terlihat dari salinan repo yang lain. Tabel §4.3 rencana tetap catatan resminya. Pemeriksaan kalender juga hanya menangkap jenis yang kosong sama sekali, jadi jumlah tiap jenis per tahun dikunci terpisah oleh tes atas kalender asli.

## 4. Perintah

Belum boleh dijalankan dengan data asli.

```bash
# Jumlah hari yang dilewati, dari kalender saja. Dilaporkan ke owner sebelum izin run.
python -m xauusd.riset_h1.kalender

# Satu run
python -m xauusd.riset_h1.jalankan --strategi h1 --tahap penemuan --data <csv> --source-tz <zona> \
    --izin <tautan komentar izin owner> --sha-kode <40 hex> --sha-data <64 hex>

# Hitung ulang dengan SHA yang sama. Hanya menjawab COCOK atau TIDAK COCOK.
python -m xauusd.riset_h1.jalankan --verify <manifest.json> --data <csv>
```

H1-T6 dan tahap berikutnya juga butuh `--sebelumnya <manifest>` untuk setiap run yang disyaratkan. Hasilnya disimpan di `data/diagnostics/riset_h1/`, yang diabaikan Git.

## 5. Daftar periksa sesudah run

Dikerjakan sesi lain, **sama persis untuk hasil lolos dan gagal**. Semua butir dijawab sebelum hasil dinyatakan sah. Satu jawaban "tidak" berarti berhenti dan lapor.

**Izin dan identitas**

- [ ] Izin owner ada, terbit sebelum run, dan menyebut SHA kode dan data yang sama dengan manifest.
- [ ] SHA kode itu sudah direview independen, dan `xauusd_dirty` bernilai false.
- [ ] SHA-256 berkas data dihitung ulang dan cocok.
- [ ] Jumlah run sampai saat ini cocok dengan §4.3, termasuk run yang berhenti. `mulai.json` dan `mulai_ulang.json` diperiksa.
- [ ] `--verify` dijalankan di mesin yang memegang data, dan hasilnya COCOK.

**Data dan kalender**

- [ ] Bar pertama dan terakhir ada di dalam tahap, dan jumlah bar per tahun wajar.
- [ ] Semua temuan `cekdata` dibaca, termasuk zona waktu.
- [ ] SHA kalender di manifest sama dengan berkas di repo. Jumlah hari yang dilewati sama dengan laporan ke owner sebelum run.
- [ ] Jumlah hari dengan bar 14.00–15.00 yang hilang, bar entry yang hilang, dan `tutup_terlambat` disebut di laporan. Penyebabnya diperiksa bila jumlahnya mencolok.

**Trade**

- [ ] Setiap setup yang dilewati punya sebab. Bila `batas_rugi_posisi_terbuka_atau_data_habis` lebih dari nol, tiap kejadiannya dijelaskan satu per satu.
- [ ] 20 trade dihitung ulang dengan tangan dari data harga: 5 per alasan exit (SL, TP, breakeven, jam tutup), dipilih acak dengan seed yang ditulis di laporan. Yang dicek: M, ATR, bias, SL, TP, lot, harga exit dan biaya.
- [ ] 10 hari tanpa trade diperiksa alasannya, juga dipilih acak.
- [ ] Semua trade masuk pukul 15.15 London, Senin–Kamis, paling banyak satu per hari, dan tidak ada yang masuk di masa pemanasan.
- [ ] Tidak ada posisi yang melewati 23.45 WIB, selain yang ditandai `tutup_terlambat`. Untuk H1-T6 berlaku juga batas 16.45 London.
- [ ] Tidak ada exit `time_stop` atau `trail_stop`.

**Angka dan kesimpulan**

- [ ] PF, max drawdown, expectancy dan jumlah trade dihitung ulang dari `trade_biaya_stress.csv` dengan alat lain. Max drawdown juga memakai rugi yang belum direalisasi, jadi angka dari daftar trade saja bisa lebih kecil.
- [ ] Verdict hanya memakai `biaya_stress`. `base`, per tahun, BUY/SELL dan sebelum/sejak 20 Maret 2015 ditulis sebagai keterangan.
- [ ] Untuk memilih H1 atau H1-T6, kedua syarat §4.2 dicek dengan angka yang belum dibulatkan (`angka_mentah`).
- [ ] Laporan memuat celah blackout Ketua Fed, jumlah acara mendadak, dan jumlah acara yang waktu pengumumannya tidak jelas.
- [ ] Laporan menyebut bahwa hasilnya tidak berlaku untuk akun $1.000, dan tidak memuat usul mengubah parameter.
- [ ] Bila ada bug, tindakannya mengikuti tabel "Run rusak dan ulangan" di §4.2. Bila dua baris berlaku, yang lebih ketat yang dipakai.
